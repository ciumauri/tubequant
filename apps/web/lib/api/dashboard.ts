/**
 * API do dashboard — resumo e outliers.
 */
import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';

/** FastAPI: `detail` como string, lista de validação ou objeto. */
function stringifyApiDetail(detail: unknown): string {
  if (detail == null) return '';
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === 'string') return item;
        if (item && typeof item === 'object' && 'msg' in item) {
          return String((item as { msg?: unknown }).msg ?? '');
        }
        try {
          return JSON.stringify(item);
        } catch {
          return '';
        }
      })
      .filter((s) => s.length > 0)
      .join('; ');
  }
  if (typeof detail === 'object' && detail !== null && 'msg' in detail) {
    return String((detail as { msg?: unknown }).msg ?? '');
  }
  return '';
}

export interface DashboardSummary {
  total_videos: number;
  avg_vph: number | null;
  total_outliers: number;
  total_channels: number;
}

export interface OutlierVideoItem {
  id: string;
  title: string | null;
  channel_id: string;
  channel_title: string | null;
  last_vph: number | null;
  total_views: number | null;
  thumbnail_url: string | null;
  published_at: string | null;
}

export interface OutlierTitleItem {
  id: string;
  title: string;
  channel_title: string | null;
  last_vph: number | null;
  total_views: number | null;
  published_at: string | null;
  is_short: boolean;
}

/** Vídeo raspado do YouTube (por país e nicho/subnicho) para o dashboard. */
export interface ScrapedVideoItem {
  video_id: string;
  title: string | null;
  view_count_text: string | null;
  channel_title: string | null;
  thumbnail_url: string | null;
  source: string;
  country: string | null;
  scraped_at: string | null;
  /** Magic Score 0-100 (viabilidade da keyword/nicho). */
  magic_score?: number | null;
  /** Vídeo outlier: views > subs*6 (furou a bolha). */
  is_outlier?: boolean;
  /** Usuário favoritou este outlier (Dia 1 validação). */
  is_favorited?: boolean;
  /** Número de views parseado (para filtros). */
  view_count?: number | null;
  /** Shorts (<=60s) vs vídeo longo. */
  is_short?: boolean;
  /** ID do canal (UCxxxx), extraído via scraping. */
  channel_id?: string | null;
  /** Inscritos do canal, obtido via scraping da página do canal. */
  channel_sub_count?: number | null;
  /** Texto relativo de publicação (ex: "5 days ago"). */
  published_time_text?: string | null;
  /** Ratio views/inscritos (ex: 15 = 15x) para badge SUPER OUTLIER / OUTLIER. */
  outlier_ratio?: number | null;
}

/** Filtros disponíveis para vídeos raspados. */
export interface ScrapedVideosFilters {
  countries: string[];
  sources: string[];
}

/** Resposta da busca live com paginação. */
export interface SearchVideosLiveResponse {
  videos: ScrapedVideoItem[];
  next_token: string | null;
  /** Quantos vídeos enriquecidos foram enviados ao upsert do índice global (undefined se não aplicável). */
  discovery_index_candidates?: number | null;
  discovery_index_write_ok?: boolean | null;
  discovery_index_write_error?: string | null;
}

/** Nicho extraído do scraper (source + contagem de vídeos). */
export interface ScrapedNicheItem {
  source: string;
  video_count: number;
  is_subniche: boolean;
}

export interface ScrapedSubnicheItem {
  source: string;
  parent_niche: string;
  video_count: number;
}

// Interface de filtros avançados
export interface OutlierFilters {
  channel_id?: string;
  min_vph?: number;
  max_vph?: number;
  is_short?: boolean;
  date_from?: string;
  date_to?: string;
  search?: string;
  sort_by?: 'last_vph' | 'total_views' | 'published_at' | 'title';
  sort_order?: 'asc' | 'desc';
  limit?: number;
}

function getAuthHeaders(): HeadersInit {
  const token = getStoredToken();
  const headers: HeadersInit = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

/** Token expirado / inválido — UI pode redirecionar para login sem tratar como bug. */
export class ApiAuthError extends Error {
  readonly status: number;

  constructor(message: string, status = 401) {
    super(message);
    this.name = 'ApiAuthError';
    this.status = status;
    Object.setPrototypeOf(this, ApiAuthError.prototype);
  }
}

export function isApiAuthError(e: unknown): e is ApiAuthError {
  return e instanceof ApiAuthError;
}

function isUnauthorizedResponse(status: number, detail: string): boolean {
  if (status === 401 || status === 403) return true;
  return /token|expirad|autenticaç|authorization|invalid/i.test(detail);
}

function buildQueryString(filters: OutlierFilters): string {
  const params = new URLSearchParams();
  if (filters.channel_id) params.append('channel_id', filters.channel_id);
  if (filters.min_vph !== undefined) params.append('min_vph', filters.min_vph.toString());
  if (filters.max_vph !== undefined) params.append('max_vph', filters.max_vph.toString());
  if (filters.is_short !== undefined) params.append('is_short', filters.is_short.toString());
  if (filters.date_from) params.append('date_from', filters.date_from);
  if (filters.date_to) params.append('date_to', filters.date_to);
  if (filters.search) params.append('search', filters.search);
  if (filters.sort_by) params.append('sort_by', filters.sort_by);
  if (filters.sort_order) params.append('sort_order', filters.sort_order);
  if (filters.limit) params.append('limit', filters.limit.toString());
  return params.toString();
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/summary`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar resumo');
  }
  return res.json();
}

export interface ScrapedVideosOptions {
  niche?: string;
  subniche?: string;
  country?: string;
  search?: string;
  sort?: 'recent' | 'title';
  /** launch_id para contexto de validação Dia 1 (retorna is_favorited). */
  launch_id?: string;
}

export async function getScrapedVideos(
  limit = 80,
  opts?: ScrapedVideosOptions
): Promise<ScrapedVideoItem[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (opts?.niche) params.append('niche', opts.niche);
  if (opts?.subniche) params.append('subniche', opts.subniche);
  if (opts?.country) params.append('country', opts.country);
  if (opts?.search?.trim()) params.append('search', opts.search.trim());
  if (opts?.sort && (opts.sort === 'recent' || opts.sort === 'title')) params.append('sort', opts.sort);
  if (opts?.launch_id) params.append('launch_id', opts.launch_id);
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/scraped-videos?${params}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error('Erro ao carregar vídeos em alta');
  return res.json();
}

export interface KeywordSuggestionItem {
  keyword: string
  volume_score: number         // 0-100, popularidade por autocomplete (posição × frequência)
  trend: string
  frequency?: number | null    // nº de queries Alphabet Soup que retornaram esta keyword
  trends_score?: number | null // 0-100 interesse relativo YouTube via Google Trends
  /** Modo global (US/UK): CPM estimado em dólar, ex. "~$5–$30" */
  estimated_cpm_usd?: string | null
  /** 0-100, bônus quando contém palavra de retenção (curiosidade/mistério) */
  opportunity_score?: number | null
}

export interface SuggestKeywordsResponse {
  keywords: KeywordSuggestionItem[]
}

/** Tendências reais por região (YouTube Autocomplete). Brasil e Global (US). Nada mocado. */
export interface TrendingSeedsResponse {
  brasil: string[]
  global: string[]
}

export async function getTrendingSeeds(): Promise<TrendingSeedsResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/trending-seeds`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao carregar tendências')
  return res.json()
}

/** Motor A: Sugestões de keywords via YouTube Autocomplete Alphabet Soup. global_mode: traduz para EN, busca US e retorna CPM est. USD. */
export async function suggestKeywords(
  query: string,
  opts?: { country?: string; max_suggestions?: number; expand?: boolean; launch_id?: string; global_mode?: boolean }
): Promise<SuggestKeywordsResponse> {
  const params = new URLSearchParams({ q: query.trim() })
  if (opts?.country) params.append('country', opts.country)
  if (opts?.max_suggestions != null) params.append('max_suggestions', String(opts.max_suggestions))
  if (opts?.expand) params.append('expand', 'true')
  if (opts?.launch_id) params.append('launch_id', opts.launch_id)
  if (opts?.global_mode) params.append('global_mode', 'true')
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/suggest-keywords?${params}`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao sugerir keywords')
  return res.json()
}

/**
 * Busca vídeos no YouTube em tempo real. Vídeos enriquecidos são upsert no índice global
 * `youtube_video_discovery_cache` (Descoberta / outliers em cache). global_mode: EUA/UK, CPM em USD.
 */
export async function searchVideosLive(
  query: string,
  opts?: {
    country?: string
    limit?: number
    launch_id?: string
    global_mode?: boolean
    continuation?: string
    search_type?: 'all' | 'videos' | 'shorts'
    min_views?: number
    max_views?: number
    date_range?: string
    sort_by?: string
    channel_size?: string
    outliers_only?: boolean
    recent_scan?: boolean
    exclude_music?: boolean
    subscribers_min?: number
    subscribers_max?: number
    multiplier_min?: number
    multiplier_max?: number
  }
): Promise<SearchVideosLiveResponse> {
  const params = new URLSearchParams()
  if (opts?.recent_scan) {
    params.set('recent_scan', 'true')
    if (query.trim()) params.set('q', query.trim())
  } else {
    params.set('q', query.trim())
  }
  if (opts?.country) params.append('country', opts.country)
  params.append('limit', String(opts?.limit ?? 50))
  if (opts?.launch_id) params.append('launch_id', opts.launch_id)
  if (opts?.global_mode) params.append('global_mode', 'true')
  if (opts?.continuation) params.append('continuation', opts.continuation)
  if (opts?.search_type && opts.search_type !== 'all') params.append('search_type', opts.search_type)
  if (opts?.min_views != null && opts.min_views > 0) params.append('min_views', String(opts.min_views))
  if (opts?.max_views != null && opts.max_views > 0) params.append('max_views', String(opts.max_views))
  if (opts?.date_range) params.append('date_range', opts.date_range)
  if (opts?.sort_by && opts.sort_by !== 'relevance') params.append('sort_by', opts.sort_by)
  if (opts?.channel_size) params.append('channel_size', opts.channel_size)
  if (opts?.outliers_only) params.append('outliers_only', 'true')
  if (opts?.exclude_music) params.append('exclude_music', 'true')
  if (opts?.subscribers_min != null && opts.subscribers_min > 0)
    params.append('subscribers_min', String(opts.subscribers_min))
  if (opts?.subscribers_max != null && opts.subscribers_max > 0)
    params.append('subscribers_max', String(opts.subscribers_max))
  if (opts?.multiplier_min != null && opts.multiplier_min > 0)
    params.append('multiplier_min', String(opts.multiplier_min))
  if (opts?.multiplier_max != null && opts.multiplier_max > 0)
    params.append('multiplier_max', String(opts.multiplier_max))
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/search-videos-live?${params}`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    let msg = 'Erro ao buscar vídeos';
    try {
      const err = await res.json();
      const fromDetail = stringifyApiDetail(err.detail);
      msg = (fromDetail || msg).trim() || msg;
    } catch {
      msg = `Erro ${res.status}: ${res.statusText}`;
    }
    if (res.status === 401) {
      throw new Error('Sessão expirada ou não autorizado. Faça login novamente.');
    }
    throw new Error(msg);
  }
  return res.json();
}

export async function getScrapedVideosFilters(): Promise<ScrapedVideosFilters> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/scraped-videos/filters`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error('Erro ao carregar filtros');
  return res.json();
}

/** Busca nichos principais do scraper */
export async function getScrapedNiches(): Promise<ScrapedNicheItem[]> {
  const response = await fetch(`${getApiBaseUrl()}/api/dashboard/scraped-videos/niches`, {
    method: 'GET',
    headers: getAuthHeaders(),
  })
  
  if (!response.ok) {
    throw new Error('Erro ao buscar nichos')
  }
  
  return response.json()
}

/** Busca subnichos do scraper */
export async function getScrapedSubniches(): Promise<ScrapedSubnicheItem[]> {
  const response = await fetch(`${getApiBaseUrl()}/api/dashboard/scraped-videos/subniches`, {
    method: 'GET',
    headers: getAuthHeaders(),
  })
  
  if (!response.ok) {
    throw new Error('Erro ao buscar subnichos')
  }
  
  return response.json()
}

export async function getOutliers(filters: OutlierFilters = {}): Promise<OutlierVideoItem[]> {
  const queryString = buildQueryString(filters);
  const url = `${getApiBaseUrl()}/api/dashboard/outliers${queryString ? `?${queryString}` : ''}`;
  const res = await fetch(url, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const detail = typeof err.detail === 'string' ? err.detail : '';
    if (isUnauthorizedResponse(res.status, detail)) {
      throw new ApiAuthError(detail || 'Sessão expirada. Faça login novamente.', res.status);
    }
    throw new Error(detail || 'Erro ao carregar outliers');
  }
  return res.json();
}

export async function getOutlierTitles(filters: OutlierFilters = {}): Promise<OutlierTitleItem[]> {
  const queryString = buildQueryString(filters);
  const url = `${getApiBaseUrl()}/api/dashboard/outliers/titles${queryString ? `?${queryString}` : ''}`;
  const res = await fetch(url, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const detail = typeof err.detail === 'string' ? err.detail : '';
    if (isUnauthorizedResponse(res.status, detail)) {
      throw new ApiAuthError(detail || 'Sessão expirada. Faça login novamente.', res.status);
    }
    throw new Error(detail || 'Erro ao carregar títulos');
  }
  return res.json();
}

/**
 * Exporta outliers para CSV com os filtros aplicados.
 * Inicia download automático do arquivo.
 */
export async function exportOutliersToCSV(filters: OutlierFilters = {}): Promise<void> {
  const queryString = buildQueryString({ ...filters, limit: 2000 });
  const url = `${getApiBaseUrl()}/api/dashboard/outliers/export/csv${queryString ? `?${queryString}` : ''}`;
  
  const res = await fetch(url, {
    headers: getAuthHeaders(),
  });
  
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao exportar CSV');
  }
  
  // Pega o nome do arquivo do header ou usa um padrão
  const disposition = res.headers.get('Content-Disposition');
  const filenameMatch = disposition?.match(/filename="?([^"]+)"?/);
  const filename = filenameMatch?.[1] || 'outliers.csv';
  
  // Cria blob e inicia download
  const blob = await res.blob();
  const downloadUrl = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = downloadUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(downloadUrl);
}

/**
 * Exporta títulos de outliers para CSV com os filtros aplicados.
 * Inicia download automático do arquivo.
 */
export async function exportOutlierTitlesToCSV(filters: OutlierFilters = {}): Promise<void> {
  const queryString = buildQueryString({ ...filters, limit: 2000 });
  const url = `${getApiBaseUrl()}/api/dashboard/outliers/titles/export/csv${queryString ? `?${queryString}` : ''}`;
  
  const res = await fetch(url, {
    headers: getAuthHeaders(),
  });
  
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao exportar CSV');
  }
  
  const disposition = res.headers.get('Content-Disposition');
  const filenameMatch = disposition?.match(/filename="?([^"]+)"?/);
  const filename = filenameMatch?.[1] || 'titulos_outliers.csv';
  
  const blob = await res.blob();
  const downloadUrl = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = downloadUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(downloadUrl);
}

export interface InsightsData {
  total_channels: number;
  total_videos: number;
  total_outliers: number;
  avg_vph: number;
  top_performing_channel: {
    id: string;
    title: string | null;
    avg_vph: number;
  } | null;
  fastest_growing_channel: {
    id: string;
    title: string | null;
    views_gained_7d: number;
    subs_gained_7d: number;
  } | null;
  content_distribution: {
    shorts: number;
    longs: number;
    shorts_percentage: number;
  };
  category_breakdown: Array<{
    category: string;
    avg_vph: number;
    total_channels: number;
    total_videos: number;
  }>;
  performance_trends: {
    improving: number;
    stable: number;
    declining: number;
  };
}

export async function getInsights(): Promise<InsightsData> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/insights`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar insights');
  }
  return res.json();
}

export interface TimelineData {
  date: string;
  total_views: number;
  total_subscribers: number;
}

export async function getGrowthTimeline(days: number = 30): Promise<TimelineData[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/timeline?days=${days}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar timeline');
  }
  return res.json();
}

export interface ChannelComparisonData {
  id: string;
  title: string | null;
  thumbnail_url: string | null;
  total_videos: number;
  total_views: number;
  avg_vph: number;
  outliers_count: number;
  views_gained_7d: number;
  subs_gained_7d: number;
  last_updated: string | null;
}

export async function getChannelComparison(): Promise<ChannelComparisonData[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/channel-comparison`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar comparação');
  }
  return res.json();
}
