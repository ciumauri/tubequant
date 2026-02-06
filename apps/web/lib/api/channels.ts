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
  avg_views_baseline: number | null;
  last_updated: string | null;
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
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao listar canais');
  }
  return res.json();
}

export async function addChannel(channelId: string): Promise<Channel> {
  const res = await fetch(`${getApiBaseUrl()}/api/channels`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({ channel_id: channelId }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao adicionar canal');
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
