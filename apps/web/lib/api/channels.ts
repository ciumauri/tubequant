/**
 * API de canais — listar, adicionar e remover canais rastreados.
 */
import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';

export interface Channel {
  id: string;
  user_id: string;
  title: string | null;
  thumbnail_url: string | null;
  custom_url: string | null;
  sub_count: number | null;
  view_count: number | null;
  video_count: number | null;
  avg_views_baseline: number | null;
  category: string | null;
  last_updated: string | null;
  /** Views ganhas nos últimos 7 dias (snapshots); null se sem histórico */
  views_gained_7d: number | null;
  /** Inscritos ganhos nos últimos 7 dias; null se sem histórico */
  subscribers_gained_7d: number | null;
  /** Estimativa de ganhos mensais USD (min–max) */
  estimated_earnings_min_usd: number | null;
  estimated_earnings_max_usd: number | null;
}

function getAuthHeaders(): HeadersInit {
  const token = getStoredToken();
  const headers: HeadersInit = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

export async function listChannels(): Promise<Channel[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const detail = typeof err.detail === 'string' ? err.detail : '';
    if (res.status === 401 || /token|autenticação|authorization/i.test(detail)) {
      return [];
    }
    throw new Error(detail || 'Erro ao listar canais');
  }
  const data = await res.json();
  if (Array.isArray(data)) return data;
  if (data?.items && Array.isArray(data.items)) return data.items;
  return [];
}

export async function addChannel(channelId: string, category?: string | null): Promise<Channel> {
  const body: { channel_id: string; category?: string } = { channel_id: channelId };
  if (category && category.trim()) body.category = category.trim();
  const res = await fetch(`${getApiBaseUrl()}/api/channels`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao adicionar canal');
  }
  return res.json();
}

export async function refreshChannel(channelId: string): Promise<Channel> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/${encodeURIComponent(channelId)}/refresh`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao atualizar dados do canal');
  }
  return res.json();
}

export async function updateChannel(channelId: string, data: { category?: string | null }): Promise<Channel> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/${encodeURIComponent(channelId)}`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
    body: JSON.stringify({ category: data.category }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao atualizar canal');
  }
  return res.json();
}

export async function removeChannel(channelId: string): Promise<void> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/${encodeURIComponent(channelId)}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao remover canal');
  }
}

export async function analyzeChannel(channelId: string): Promise<any> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/${encodeURIComponent(channelId)}/analyze`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao analisar canal');
  }
  return res.json();
}

/** Motor D: Modelagem de canal — Raio-X (pilares, tendência, ideias de títulos). Apenas Creator/Pro. */
export interface ChannelModelResponse {
  channel_id: string;
  channel_title: string;
  channel_thumbnail_url: string;
  channel_description?: string;
  channel_topic_categories?: string[];
  total_videos_analyzed: number;
  top_videos: Array<{
    id: string;
    title: string;
    view_count: number;
    thumbnail_url?: string;
    published_at?: string;
    description?: string;
    category_id?: string;
    tags?: string[];
    topic_categories?: string[];
    /** Duração em segundos (YouTube contentDetails) quando disponível */
    duration_seconds?: number | null;
  }>;
  pillars: Array<{ topic_label: string; pct_views: number; avg_views: number; video_count: number; sample_titles?: string[] }>;
  trend: 'up' | 'down' | 'stable';
  suggested_titles: string[];
  channel_subscriber_count?: number | null;
  channel_video_count?: number | null;
  channel_view_count?: number | null;
}

export async function modelChannel(channelUrlOrId: string): Promise<ChannelModelResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/model`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({ channel_url_or_id: channelUrlOrId.trim() }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    if (res.status === 402) {
      const d = typeof err.detail === 'object' ? err.detail : {};
      throw new Error((d as { message?: string }).message || 'Modelagem de canal disponível nos planos Creator e Pro. Faça upgrade.');
    }
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao modelar canal');
  }
  return res.json();
}

/** Gera 3 títulos que misturam os pilares (top assuntos) do canal. Creator/Pro. */
export async function modelChannelStrategy(
  pillarLabels: string[],
  channelTitle?: string | null
): Promise<{ suggested_strategy_titles: string[] }> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/model/strategy`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({
      pillar_labels: pillarLabels.filter(Boolean),
      channel_title: channelTitle ?? undefined,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    if (res.status === 402) {
      const d = typeof err.detail === 'object' ? err.detail : {};
      throw new Error((d as { message?: string }).message || 'Recurso disponível nos planos Creator e Pro.');
    }
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao gerar estratégia');
  }
  return res.json();
}

/** Ritmo e gancho inferidos a partir de legendas públicas (Motor D). */
export interface VideoScriptStructureOut {
  total_duration_sec: number;
  segment_count: number;
  median_segment_duration_sec: number;
  segments_per_minute: number;
  pacing_label: string;
  hook_window_sec: number;
  words_in_hook_ratio: number;
  total_words: number;
  hints: string[];
}

export interface ChannelVideoEnrichResponse {
  video_id: string;
  transcript_available: boolean;
  transcript_error?: string | null;
  structure?: VideoScriptStructureOut | null;
  seo?: {
    success: boolean;
    topic: string;
    primary_keyword: string;
    viral_titles: string[];
    youtube_description: string;
    tags: string;
    chapters: string;
    hashtags: string[];
    metadata?: Record<string, unknown>;
    error?: string;
  } | null;
  seo_error?: string | null;
}

export interface ChannelVideoCommentItem {
  text: string;
  author: string;
}

export interface ChannelVideoCommentsResponse {
  video_id: string;
  items: ChannelVideoCommentItem[];
  unavailable_reason?: string | null;
}

/**
 * Legendas → SEO Extractor Plus + heurística de ritmo (sem substituir /api/script-modeling/mirror).
 */
export async function enrichChannelModelVideo(
  videoId: string,
  runSeo: boolean = true
): Promise<ChannelVideoEnrichResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/model/enrich-video`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({ video_id: videoId.trim(), run_seo: runSeo }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    if (res.status === 402) {
      const d = typeof err.detail === 'object' ? err.detail : {};
      throw new Error((d as { message?: string }).message || 'Recurso disponível nos planos Creator e Pro.');
    }
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao enriquecer vídeo');
  }
  return res.json();
}

export async function getChannelModelVideoComments(videoId: string): Promise<ChannelVideoCommentsResponse> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/channels/model/video-comments/${encodeURIComponent(videoId.trim())}`,
    { headers: getAuthHeaders() }
  );
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    if (res.status === 402) {
      const d = typeof err.detail === 'object' ? err.detail : {};
      throw new Error((d as { message?: string }).message || 'Recurso disponível nos planos Creator e Pro.');
    }
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar comentários');
  }
  return res.json();
}

/** Histórico de crescimento (snapshots) — date, view_count, sub_count, video_count */
export interface GrowthHistoryEntry {
  date: string;
  view_count: number;
  sub_count: number;
  video_count?: number;
}

export async function getChannelGrowthHistory(
  channelId: string,
  days: number = 30
): Promise<GrowthHistoryEntry[]> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/channels/${encodeURIComponent(channelId)}/growth-history?days=${days}`,
    { headers: getAuthHeaders() }
  );
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar histórico de crescimento');
  }
  return res.json();
}

/**
 * Extrai o ID do canal ou handle a partir de URL/texto.
 * Aceita: ID (UC...), URL youtube.com/channel/UC..., URL youtube.com/@handle, ou @handle.
 */
export function parseChannelId(input: string): string | null {
  const trimmed = input.trim();
  if (!trimmed) return null;
  // Já é um ID (YouTube channel IDs começam com UC e têm 24 caracteres)
  if (/^UC[\w-]{22}$/.test(trimmed)) return trimmed;
  // URL: youtube.com/channel/UC...
  const channelMatch = trimmed.match(/youtube\.com\/channel\/(UC[\w-]{22})/i);
  if (channelMatch) return channelMatch[1];
  // URL: youtube.com/@handle (custom URL)
  const handleMatch = trimmed.match(/youtube\.com\/@([\w.-]+)/i);
  if (handleMatch) return `@${handleMatch[1]}`;
  // Apenas @handle ou handle (texto)
  if (/^@?[\w.-]+$/.test(trimmed)) return trimmed.startsWith('@') ? trimmed : `@${trimmed}`;
  return null;
}
