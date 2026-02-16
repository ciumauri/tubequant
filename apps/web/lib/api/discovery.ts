/**
 * API de Discovery — mesmo padrão do auth.ts
 */
import { API_BASE_URL, getApiBaseUrl } from './config';
import { getStoredToken } from './auth';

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

export async function searchChannels(params: {
  q: string;
  min_subscribers?: number;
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

  const response = await fetch(`${API_BASE_URL}/api/discovery/search?${searchParams}`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    let errorMessage = 'Erro na busca de canais';
    try {
      const error = await response.json();
      const errorDetail = error.detail || error.message || errorMessage;
      
      // Tratar especificamente erro de API key não configurada
      if (errorDetail.includes('API key do YouTube não configurada')) {
        return []; // Retornar array vazio em vez de lançar erro
      }
      
      // Tratar especificamente erro de quota do YouTube
      if (errorDetail.includes('quota') || errorDetail.includes('exceeded')) {
        errorMessage = 'Limite diário da API do YouTube atingido. Tente novamente amanhã ou use termos de busca mais específicos.';
        // Para erros de quota, retornar array vazio em vez de lançar erro
        return [];
      } else {
        errorMessage = errorDetail;
      }
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}

export async function getNiches(): Promise<NicheResult[]> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para ver os nichos');

  const response = await fetch(`${API_BASE_URL}/api/discovery/niches`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    let errorMessage = 'Erro ao buscar nichos';
    try {
      const error = await response.json();
      const errorDetail = error.detail || error.message || errorMessage;
      
      // Tratar especificamente erro de API key não configurada
      if (errorDetail.includes('API key do YouTube não configurada')) {
        return []; // Retornar array vazio em vez de lançar erro
      }
      
      // Tratar especificamente erro de quota do YouTube
      if (errorDetail.includes('quota') || errorDetail.includes('exceeded')) {
        errorMessage = 'Limite diário da API do YouTube atingido. Tente novamente amanhã.';
        // Para erros de quota, retornar array vazio em vez de lançar erro
        return [];
      } else {
        errorMessage = errorDetail;
      }
    } catch {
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

  const response = await fetch(`${API_BASE_URL}/api/discovery/recommendations?${searchParams}`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    let errorMessage = 'Erro ao buscar recomendações';
    try {
      const error = await response.json();
      const errorDetail = error.detail || error.message || errorMessage;
      
      // Tratar especificamente erro de quota do YouTube
      if (errorDetail.includes('quota') || errorDetail.includes('exceeded')) {
        errorMessage = 'Limite diário da API do YouTube atingido. Tente novamente amanhã ou use termos de busca mais específicos.';
        // Para erros de quota, retornar array vazio em vez de lançar erro
        return [];
      } else {
        errorMessage = errorDetail;
      }
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}
