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
        return [];
      }
      errorMessage = errorDetail;
    } catch (e) {
      if (e instanceof Error && e.message.startsWith('Sessão expirada')) throw e;
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}
