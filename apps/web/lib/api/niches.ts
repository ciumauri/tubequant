/**
 * API de nichos — explorar categorias dos canais.
 */

/** Categorias sugeridas para canais (mantido para compatibilidade). */
export const SUGGESTED_CATEGORIES = [
  'Tecnologia',
  'Finanças',
  'Gaming',
  'Saúde',
  'Educação',
  'Culinária',
  'IA Generativa',
  'Renda Extra Online',
  'Marketing Digital',
  'Empreendedorismo',
  'Investimentos',
  'Criptomoedas',
  'Desenvolvimento Pessoal',
  'Fitness',
  'Beleza',
  'Moda',
  'Viagens',
  'Automóveis',
  'Música',
  'Cinema',
  'Livros',
  'Fotografia',
  'Artes',
  'Esportes',
  'Tecnologia Educacional',
  'Negócios Online',
  'E-commerce',
  'Redes Sociais',
  'Produtividade',
  'Sustentabilidade',
  'Pets',
  'Jardinagem',
  'DIY e Faça Você Mesmo',
  'Games',
  'Animes',
  'História',
  'Ciência',
  'Psicologia',
  'Relacionamentos',
  'Família',
  'Carreira',
  'Vendas',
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
