/**
 * API de Discovery — mesmo padrão do auth.ts
 */
import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';

/** FastAPI pode devolver `detail` como string, lista de erros de validação ou objeto. */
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

export interface ChannelResult {
  channel_id: string;
  title: string;
  description: string;
  thumbnail_url: string;
  subscriber_count: number;
  video_count: number;
  avg_views_per_video: number;
  country: string;
  published_at: string;
}

export interface NicheResult {
  id: string;
  name: string;
  description: string;
}

/** Resposta de GET /api/discovery/videos (YouTube Data API em tempo real). */
export interface IndexedVideoHit {
  video_id: string;
  title: string | null;
  channel_id: string;
  channel_title: string | null;
  thumbnail_url: string | null;
  published_at: string | null;
  total_views: number;
  last_vph: number | null;
  is_outlier: boolean;
  is_short: boolean;
  subscriber_count: number | null;
  views_to_baseline_ratio: number | null;
}

export interface IndexedVideoSearchResponse {
  pagination: { total: number; from: number; size: number };
  hits: IndexedVideoHit[];
  meta: {
    source?: string;
    index_scope?: string;
    max_videos_per_channel?: number;
    sort_requested: string;
    sort_applied: string;
    ignored_filter_params: string[];
    /** `"user"` = chave em Dados Híbridos; `"server"` = `YOUTUBE_API_KEY` (mesmo fallback do worker). */
    youtube_key_source?: 'user' | 'server';
    youtube_pages_fetched?: number;
    /** Multiplicador mínimo efetivo (views÷inscritos). */
    outlier_min_multiplier_applied?: number;
    /** Definição do multiplicador na API (ex.: views por inscrito). */
    multiplier_metric?: string;
    short_detection?: string;
    exclude_music?: boolean;
  };
}

export type IndexedVideoSortBy =
  | 'relevance'
  | 'views'
  | 'published_at'
  | 'z_score'
  | 'multiplier'
  | 'revenue'
  | 'rpm'
  | 'vph';

export async function searchIndexedVideos(params: {
  q?: string;
  search_by?: 'topic' | 'title_pattern';
  sort_by?: IndexedVideoSortBy;
  sort_order?: 'asc' | 'desc';
  recency?: 'all_time' | 'year' | '6months' | '3months' | 'month';
  content_type?: 'all' | 'video' | 'short';
  region_code?: string;
  subscribers_from?: number;
  subscribers_to?: number;
  views_from?: number;
  views_to?: number;
  multiplier_from?: number;
  multiplier_to?: number;
  outliers_only?: boolean;
  exclude_niche?: string[];
  from?: number;
  size?: number;
  monetization?: boolean;
  revenue_from?: number;
  revenue_to?: number;
  rpm_from?: number;
  rpm_to?: number;
  language?: string[];
  classification_quality?: 'positive' | 'neutral' | 'negative';
  classification_is_faceless?: boolean;
  duration_minutes_from?: number;
  duration_minutes_to?: number;
  /** Se true (padrão na API), exclui categoria Music e canais * - Topic. */
  exclude_music?: boolean;
}): Promise<IndexedVideoSearchResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para pesquisar vídeos no YouTube');

  const sp = new URLSearchParams();
  if (params.q != null && params.q !== '') sp.set('q', params.q);
  if (params.search_by) sp.set('search_by', params.search_by);
  if (params.sort_by) sp.set('sort_by', params.sort_by);
  if (params.sort_order) sp.set('sort_order', params.sort_order);
  if (params.recency && params.recency !== 'all_time') sp.set('recency', params.recency);
  if (params.content_type && params.content_type !== 'all') sp.set('content_type', params.content_type);
  if (params.region_code != null && params.region_code.trim() !== '')
    sp.set('region_code', params.region_code.trim().toUpperCase().slice(0, 2));
  if (params.subscribers_from != null && params.subscribers_from > 0)
    sp.set('subscribers_from', String(params.subscribers_from));
  if (params.subscribers_to != null && params.subscribers_to > 0)
    sp.set('subscribers_to', String(params.subscribers_to));
  if (params.views_from != null && params.views_from > 0) sp.set('views_from', String(params.views_from));
  if (params.views_to != null && params.views_to > 0) sp.set('views_to', String(params.views_to));
  if (params.multiplier_from != null && params.multiplier_from > 0)
    sp.set('multiplier_from', String(params.multiplier_from));
  if (params.multiplier_to != null && params.multiplier_to > 0)
    sp.set('multiplier_to', String(params.multiplier_to));
  if (params.outliers_only) sp.set('outliers_only', 'true');
  for (const ex of params.exclude_niche ?? []) {
    if (ex.trim()) sp.append('exclude_niche', ex.trim());
  }
  if (params.from != null) sp.set('from', String(params.from));
  if (params.size != null) sp.set('size', String(params.size));
  if (params.monetization === true) sp.set('monetization', 'true');
  if (params.monetization === false) sp.set('monetization', 'false');
  if (params.revenue_from != null) sp.set('revenue_from', String(params.revenue_from));
  if (params.revenue_to != null) sp.set('revenue_to', String(params.revenue_to));
  if (params.rpm_from != null) sp.set('rpm_from', String(params.rpm_from));
  if (params.rpm_to != null) sp.set('rpm_to', String(params.rpm_to));
  for (const lang of params.language ?? []) {
    if (lang.trim()) sp.append('language', lang.trim());
  }
  if (params.classification_quality) sp.set('classification_quality', params.classification_quality);
  if (params.classification_is_faceless === true) sp.set('classification_is_faceless', 'true');
  if (params.classification_is_faceless === false) sp.set('classification_is_faceless', 'false');
  if (params.duration_minutes_from != null) sp.set('duration_minutes_from', String(params.duration_minutes_from));
  if (params.duration_minutes_to != null) sp.set('duration_minutes_to', String(params.duration_minutes_to));
  if (params.exclude_music !== undefined) sp.set('exclude_music', params.exclude_music ? 'true' : 'false');

  const response = await fetch(`${getApiBaseUrl()}/api/discovery/videos?${sp}`, {
    headers: {
      Authorization: `Bearer ${token}`,
      'Cache-Control': 'no-cache',
      Pragma: 'no-cache',
    },
    cache: 'no-store',
  });

  if (!response.ok) {
    let errorMessage = 'Erro na pesquisa de vídeos (YouTube)';
    try {
      const error = await response.json();
      const fromDetail = stringifyApiDetail(error.detail);
      errorMessage = (fromDetail || errorMessage).trim() || errorMessage;
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    if (response.status === 401) {
      throw new Error('Sessão expirada ou não autorizado. Faça login novamente.');
    }
    throw new Error(errorMessage);
  }

  return response.json();
}

export async function searchChannels(params: {
  q: string;
  min_subscribers?: number;
  max_subscribers?: number;
  country?: string;
  max_results?: number;
}): Promise<ChannelResult[]> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para buscar canais');

  const searchParams = new URLSearchParams();
  searchParams.set('q', params.q);
  if (params.min_subscribers) searchParams.set('min_subscribers', params.min_subscribers.toString());
  if (params.country) searchParams.set('country', params.country);
  if (params.max_results) searchParams.set('max_results', params.max_results.toString());
  if (typeof params.max_subscribers === 'number' && !Number.isNaN(params.max_subscribers)) {
    searchParams.set('max_subscribers', String(params.max_subscribers));
  }

  const response = await fetch(`${getApiBaseUrl()}/api/discovery/search?${searchParams}`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    let errorMessage = 'Erro na busca de canais';
    try {
      const error = await response.json();
      const fromDetail = stringifyApiDetail(error.detail);
      const fromMessage = typeof error.message === 'string' ? error.message : '';
      const errorDetail = (fromDetail || fromMessage || errorMessage).trim() || errorMessage;
      const lower = errorDetail.toLowerCase();

      if (response.status === 401) {
        throw new Error('Sessão expirada ou não autorizado. Faça login novamente.');
      }

      // Tratar especificamente erro de API key não configurada
      if (lower.includes('api key do youtube não configurada')) {
        return []; // Retornar array vazio em vez de lançar erro
      }

      // Tratar especificamente erro de quota do YouTube
      if (lower.includes('quota') || lower.includes('exceeded')) {
        errorMessage = 'Limite diário da API do YouTube atingido. Tente novamente amanhã ou use termos de busca mais específicos.';
        // Para erros de quota, retornar array vazio em vez de lançar erro
        return [];
      } else {
        errorMessage = errorDetail;
      }
    } catch (e) {
      if (e instanceof Error && e.message.startsWith('Sessão expirada')) throw e;
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}

export async function getNiches(): Promise<NicheResult[]> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para ver os nichos');

  const response = await fetch(`${getApiBaseUrl()}/api/discovery/niches`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    let errorMessage = 'Erro ao buscar nichos';
    try {
      const error = await response.json();
      const fromDetail = stringifyApiDetail(error.detail);
      const fromMessage = typeof error.message === 'string' ? error.message : '';
      const errorDetail = (fromDetail || fromMessage || errorMessage).trim() || errorMessage;
      const lower = errorDetail.toLowerCase();

      if (response.status === 401) {
        throw new Error('Sessão expirada ou não autorizado. Faça login novamente.');
      }

      if (lower.includes('api key do youtube não configurada')) {
        return [];
      }

      if (lower.includes('quota') || lower.includes('exceeded')) {
        errorMessage = 'Limite diário da API do YouTube atingido. Tente novamente amanhã.';
        return [];
      } else {
        errorMessage = errorDetail;
      }
    } catch (e) {
      if (e instanceof Error && e.message.startsWith('Sessão expirada')) throw e;
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}

export async function getRecommendations(params: {
  niche: string;
  limit?: number;
}): Promise<ChannelResult[]> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para ver recomendações');

  const searchParams = new URLSearchParams();
  searchParams.set('niche', params.niche);
  if (params.limit) searchParams.set('limit', params.limit.toString());

  const response = await fetch(`${getApiBaseUrl()}/api/discovery/recommendations?${searchParams}`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    let errorMessage = 'Erro ao buscar recomendações';
    try {
      const error = await response.json();
      const fromDetail = stringifyApiDetail(error.detail);
      const fromMessage = typeof error.message === 'string' ? error.message : '';
      const errorDetail = (fromDetail || fromMessage || errorMessage).trim() || errorMessage;
      const lower = errorDetail.toLowerCase();

      if (response.status === 401) {
        throw new Error('Sessão expirada ou não autorizado. Faça login novamente.');
      }

      if (lower.includes('api key do youtube não configurada')) {
        return [];
      }

      if (lower.includes('quota') || lower.includes('exceeded')) {
        errorMessage = 'Limite diário da API do YouTube atingido. Tente novamente amanhã.';
        return [];
      } else {
        errorMessage = errorDetail;
      }
    } catch (e) {
      if (e instanceof Error && e.message.startsWith('Sessão expirada')) throw e;
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}

export interface DiscoveryFeedVideoStats {
  views: number | null;
  z_score: number | null;
  performance_multiplier: number | null;
  is_explosive: boolean;
}

export interface DiscoveryFeedChannelBaseline {
  mean_view_count: number;
  std_view_count: number | null;
  sample_n: number;
}

export interface DiscoveryFeedItem {
  video_id: string;
  title: string | null;
  thumbnail: string | null;
  channel_id: string | null;
  channel: string | null;
  /** "short" | "long" — definido na extração YouTube */
  video_format?: 'short' | 'long' | string;
  duration_seconds?: number | null;
  published_at?: string | null;
  channel_subscriber_count?: number | null;
  stats: DiscoveryFeedVideoStats;
  channel_baseline?: DiscoveryFeedChannelBaseline | null;
  /** ISO 639-1 (pt, en, es, …) para badge no card */
  content_language?: string | null;
  /** Classificação persistida na ingestão; null = pendente */
  is_faceless?: boolean | null;
}

export interface DiscoveryFeedResponse {
  items: DiscoveryFeedItem[];
  meta: {
    min_z_score: number;
    days_ago: number | null;
    count: number;
    offset: number;
    limit: number;
    has_more: boolean;
    published_at_missing_in_index?: number | null;
    faceless_unclassified_in_index?: number | null;
  };
}

/** GET /api/discovery/top-outliers — índice global (mesmo conjunto para qualquer usuário autenticado). */
export async function getDiscoveryTopOutliers(params: {
  min_z_score?: number;
  days_ago?: number | null;
  discovered_within_days?: number;
  q?: string;
  sort_by?: IndexedVideoSortBy;
  subscribers_min?: number;
  subscribers_max?: number;
  views_min?: number;
  views_max?: number;
  multiplier_min?: number;
  multiplier_max?: number;
  country?: string;
  content_type?: 'all' | 'video' | 'short';
  duration_minutes_from?: number;
  duration_minutes_to?: number;
  exclude_music?: boolean;
  monetization?: boolean;
  faceless_only?: boolean;
  revenue_from?: number;
  revenue_to?: number;
  rpm_from?: number;
  rpm_to?: number;
  authenticity?: 'high' | 'general' | 'low';
  exclude_niche?: string[];
  include_category_keyword?: string[];
  languages?: string[];
  limit?: number;
  offset?: number;
}): Promise<DiscoveryFeedResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para ver o feed de discovery');

  const sp = new URLSearchParams();
  if (params.min_z_score !== undefined && params.min_z_score !== null) {
    sp.set('min_z_score', String(params.min_z_score));
  }
  if (params.days_ago !== undefined && params.days_ago !== null) {
    sp.set('days_ago', String(params.days_ago));
  }
  if (params.discovered_within_days != null && params.discovered_within_days > 0) {
    sp.set('discovered_within_days', String(params.discovered_within_days));
  }
  const q = params.q?.trim();
  if (q) sp.set('q', q);
  if (params.subscribers_min != null && params.subscribers_min > 0) {
    sp.set('subscribers_min', String(params.subscribers_min));
  }
  if (params.subscribers_max != null && params.subscribers_max > 0) {
    sp.set('subscribers_max', String(params.subscribers_max));
  }
  if (params.views_min != null && params.views_min > 0) sp.set('views_min', String(params.views_min));
  if (params.views_max != null && params.views_max > 0) sp.set('views_max', String(params.views_max));
  if (params.multiplier_min != null && params.multiplier_min > 0) {
    sp.set('multiplier_min', String(params.multiplier_min));
  }
  if (params.multiplier_max != null && params.multiplier_max > 0) {
    sp.set('multiplier_max', String(params.multiplier_max));
  }
  if (params.country?.trim()) sp.set('country', params.country.trim().toUpperCase());
  if (params.content_type && params.content_type !== 'all') {
    sp.set('content_type', params.content_type);
  }
  if (params.duration_minutes_from != null && params.duration_minutes_from > 0) {
    sp.set('duration_minutes_from', String(params.duration_minutes_from));
  }
  if (params.duration_minutes_to != null && params.duration_minutes_to > 0) {
    sp.set('duration_minutes_to', String(params.duration_minutes_to));
  }
  if (params.exclude_music === false) sp.set('exclude_music', 'false');
  if (params.sort_by) sp.set('sort_by', params.sort_by);
  if (params.monetization === true) sp.set('monetization', 'true');
  if (params.faceless_only === true) sp.set('faceless_only', 'true');
  if (params.revenue_from != null && params.revenue_from > 0) {
    sp.set('revenue_from', String(params.revenue_from));
  }
  if (params.revenue_to != null && params.revenue_to > 0) {
    sp.set('revenue_to', String(params.revenue_to));
  }
  if (params.rpm_from != null && params.rpm_from > 0) sp.set('rpm_from', String(params.rpm_from));
  if (params.rpm_to != null && params.rpm_to > 0) sp.set('rpm_to', String(params.rpm_to));
  if (params.authenticity) sp.set('authenticity', params.authenticity);
  for (const ex of params.exclude_niche ?? []) {
    if (ex.trim()) sp.append('exclude_niche', ex.trim());
  }
  for (const kw of params.include_category_keyword ?? []) {
    if (kw.trim()) sp.append('include_category_keyword', kw.trim());
  }
  for (const lang of params.languages ?? []) {
    if (lang.trim()) sp.append('language', lang.trim());
  }
  if (params.limit != null && params.limit > 0) sp.set('limit', String(params.limit));
  if (params.offset != null && params.offset > 0) sp.set('offset', String(params.offset));

  const response = await fetch(`${getApiBaseUrl()}/api/discovery/top-outliers?${sp}`, {
    headers: {
      Authorization: `Bearer ${token}`,
      'Cache-Control': 'no-cache',
    },
    cache: 'no-store',
  });

  if (!response.ok) {
    let errorMessage = 'Erro ao carregar feed de discovery';
    try {
      const error = await response.json();
      errorMessage = (stringifyApiDetail(error.detail) || errorMessage).trim() || errorMessage;
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    if (response.status === 401) {
      throw new Error('Sessão expirada ou não autorizado. Faça login novamente.');
    }
    throw new Error(errorMessage);
  }

  const data = (await response.json()) as DiscoveryFeedResponse;
  const items = Array.isArray(data?.items) ? data.items : [];
  return {
    ...data,
    items: items.map((it) => ({
      ...it,
      channel_baseline: it.channel_baseline
        ? {
            ...it.channel_baseline,
            mean_view_count: coerceApiNumber(it.channel_baseline.mean_view_count) ?? 0,
            std_view_count: coerceApiNumber(it.channel_baseline.std_view_count),
            sample_n: coerceApiNumber(it.channel_baseline.sample_n) ?? 0,
          }
        : it.channel_baseline,
    })),
    meta: {
      ...data.meta,
      min_z_score: coerceApiNumber(data.meta?.min_z_score) ?? 0,
      days_ago: coerceApiNumber(data.meta?.days_ago),
      count: coerceApiNumber(data.meta?.count) ?? items.length,
      offset: coerceApiNumber(data.meta?.offset) ?? 0,
      limit: coerceApiNumber(data.meta?.limit) ?? 50,
      has_more: Boolean(data.meta?.has_more),
    },
  };
}

export interface DiscoveryIndexCountryCountsResponse {
  total_indexed: number;
  by_country: Record<string, number>;
}

/** GET /api/discovery/index-country-counts — totais globais do índice (badges UX; mesmo para qualquer usuário). */
export async function getDiscoveryIndexCountryCounts(): Promise<DiscoveryIndexCountryCountsResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para ver contagens do índice');

  const response = await fetch(`${getApiBaseUrl()}/api/discovery/index-country-counts`, {
    headers: {
      Authorization: `Bearer ${token}`,
      'Cache-Control': 'no-cache',
    },
    cache: 'no-store',
  });

  if (!response.ok) {
    let errorMessage = 'Erro ao carregar contagens por país';
    try {
      const error = await response.json();
      errorMessage = (stringifyApiDetail(error.detail) || errorMessage).trim() || errorMessage;
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    if (response.status === 401) {
      throw new Error('Sessão expirada ou não autorizado. Faça login novamente.');
    }
    throw new Error(errorMessage);
  }

  const data = (await response.json()) as DiscoveryIndexCountryCountsResponse;
  return {
    total_indexed: coerceApiNumber(data.total_indexed) ?? 0,
    by_country:
      data.by_country && typeof data.by_country === 'object'
        ? Object.fromEntries(
            Object.entries(data.by_country).map(([k, v]) => [String(k).toUpperCase(), coerceApiNumber(v) ?? 0]),
          )
        : {},
  };
}

/** Alguns clientes HTTP exibem números como `{ parsedValue }`; normaliza para uso na UI. */
function coerceApiNumber(value: unknown): number | null {
  if (value == null) return null;
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  if (typeof value === 'object' && value !== null && 'parsedValue' in value) {
    const pv = (value as { parsedValue?: unknown }).parsedValue;
    if (typeof pv === 'number' && Number.isFinite(pv)) return pv;
  }
  if (typeof value === 'string') {
    const n = Number.parseFloat(value);
    return Number.isFinite(n) ? n : null;
  }
  return null;
}
