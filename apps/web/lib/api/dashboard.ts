/**
 * API do dashboard — resumo e outliers.
 */
import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';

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

function getAuthHeaders(): HeadersInit {
  const token = getStoredToken();
  const headers: HeadersInit = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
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

export interface RefreshResult {
  channels_processed: number
  videos_updated: number
  metrics_added: number
  outliers_set: number
  errors: string[]
}

export async function refreshDashboard(): Promise<RefreshResult> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/refresh`, {
    method: 'POST',
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao atualizar dados')
  }
  return res.json()
}

export async function getOutliers(): Promise<OutlierVideoItem[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/outliers`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar outliers');
  }
  return res.json();
}

export async function getOutlierTitles(): Promise<OutlierTitleItem[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/dashboard/outliers/titles`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar títulos');
  }
  return res.json();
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
