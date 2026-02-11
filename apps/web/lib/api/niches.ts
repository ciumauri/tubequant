/**
 * API de nichos — explorar categorias dos canais.
 */

/** Categorias sugeridas para canais (mesmo do backend). */
export const SUGGESTED_CATEGORIES = [
  'Tecnologia',
  'Finanças',
  'Gaming',
  'Saúde',
  'Educação',
  'Culinária',
  'IA Generativa',
  'Renda Extra Online',
];
import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';

export interface NicheItem {
  id: string;
  name: string;
  category: string;
  avg_vph: number;
  total_channels: number;
  total_videos: string;
  growth: number;
  saturation: 'low' | 'medium' | 'high';
  trend: number[];
  trend_color_var: 'success' | 'warning' | 'destructive' | 'info';
  hot: boolean;
}

export interface NicheExploreResponse {
  niches: NicheItem[];
  total_hot: number;
  total_monitored: number;
  max_growth: number;
}

function getAuthHeaders(): HeadersInit {
  const token = getStoredToken();
  const headers: HeadersInit = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

export async function getNichesExplore(): Promise<NicheExploreResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/niches/explore`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar nichos');
  }
  return res.json();
}
