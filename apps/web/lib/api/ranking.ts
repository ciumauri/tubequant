/**
 * API para ranking e estatísticas de canais
 */

import { getApiBaseUrl } from './config';

function getAuthHeaders() {
  const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : null;
  return {
    'Content-Type': 'application/json',
    ...(token && { Authorization: `Bearer ${token}` }),
  };
}

export interface ChannelRanking {
  channel_id: string;
  title: string;
  thumbnail_url: string;
  sub_count: number;
  view_count: number;
  video_count: number;
  category: string | null;
  grade: string;
  global_rank: number;
  category_rank: number | null;
  country_rank: number | null;
  growth_7d: number;
  growth_30d: number;
  estimated_monthly_earnings: number;
  created_at: string;
}

export interface RankingFilters {
  category?: string;
  country?: string;
  min_subscribers?: number;
  max_subscribers?: number;
  sort_by?: 'subscribers' | 'views' | 'growth' | 'grade';
  order?: 'asc' | 'desc';
  limit?: number;
  offset?: number;
}

export interface RankingResponse {
  channels: ChannelRanking[];
  total: number;
  has_more: boolean;
  filters_applied: RankingFilters;
}

export interface ChannelGrade {
  grade: string; // A+, A, A-, B+, B, B-, C+, C, C-, D+, D, D-, F
  score: number; // 0-100
  factors: {
    growth_rate: number;
    engagement_rate: number;
    consistency: number;
    quality_score: number;
  };
  explanation: string;
}

/**
 * Busca ranking de canais com filtros
 */
export async function getChannelRanking(filters: RankingFilters = {}): Promise<RankingResponse> {
  const params = new URLSearchParams();
  
  if (filters.category) params.append('category', filters.category);
  if (filters.country) params.append('country', filters.country);
  if (filters.min_subscribers) params.append('min_subscribers', filters.min_subscribers.toString());
  if (filters.max_subscribers) params.append('max_subscribers', filters.max_subscribers.toString());
  if (filters.sort_by) params.append('sort_by', filters.sort_by);
  if (filters.order) params.append('order', filters.order);
  if (filters.limit) params.append('limit', filters.limit.toString());
  if (filters.offset) params.append('offset', filters.offset.toString());

  const res = await fetch(`${getApiBaseUrl()}/api/channels/ranking?${params}`, {
    headers: getAuthHeaders(),
  });

  if (!res.ok) {
    throw new Error('Erro ao buscar ranking de canais');
  }

  return res.json();
}

/**
 * Busca ranking por categoria específica
 */
export async function getCategoryRanking(category: string, limit: number = 100): Promise<ChannelRanking[]> {
  return getChannelRanking({
    category,
    sort_by: 'subscribers',
    order: 'desc',
    limit
  }).then(r => r.channels);
}

/**
 * Busca ranking global (top canais)
 */
export async function getGlobalRanking(limit: number = 100): Promise<ChannelRanking[]> {
  return getChannelRanking({
    sort_by: 'subscribers',
    order: 'desc',
    limit
  }).then(r => r.channels);
}

/** Itens de /api/channels/rankings/growth (canais rastreados pelo utilizador, ordenados por views 7d). */
export interface GrowthRankingsItem {
  channel_id: string
  title: string | null
  thumbnail_url: string | null
  category: string | null
  views_gained_7d: number
  subscribers_gained_7d: number
  total_views: number | null
  total_subs: number | null
}

/**
 * Relação de crescimento (views/subs 7d) entre os canais rastreados.
 */
export async function getGrowthRanking(limit: number = 20): Promise<GrowthRankingsItem[]> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/channels/rankings/growth?limit=${encodeURIComponent(String(limit))}`,
    {
    headers: getAuthHeaders(),
  }
  );

  if (!res.ok) {
    throw new Error('Erro ao buscar ranking de crescimento');
  }

  return res.json();
}

/**
 * Calcula grade/nota de um canal
 */
export async function getChannelGrade(channelId: string): Promise<ChannelGrade> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/${channelId}/grade`, {
    headers: getAuthHeaders(),
  });

  if (!res.ok) {
    throw new Error('Erro ao calcular grade do canal');
  }

  return res.json();
}

/**
 * Busca canais similares
 */
export async function getSimilarChannels(channelId: string, limit: number = 10): Promise<ChannelRanking[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/${channelId}/similar?limit=${limit}`, {
    headers: getAuthHeaders(),
  });

  if (!res.ok) {
    throw new Error('Erro ao buscar canais similares');
  }

  return res.json();
}

/**
 * Compara dois canais
 */
export async function compareChannels(channelId1: string, channelId2: string): Promise<{
  channel1: ChannelRanking;
  channel2: ChannelRanking;
  comparison: {
    winner_subscribers: string;
    winner_views: string;
    winner_growth: string;
    winner_grade: string;
  };
}> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels/compare?channel1=${channelId1}&channel2=${channelId2}`, {
    headers: getAuthHeaders(),
  });

  if (!res.ok) {
    throw new Error('Erro ao comparar canais');
  }

  return res.json();
}
