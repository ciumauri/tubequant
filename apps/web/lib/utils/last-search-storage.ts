/**
 * Persiste a última pesquisa/consulta por tela em sessionStorage.
 * Chave por identificador da tela (ex: channel_discovery, video_explorer).
 */

const PREFIX = 'tubequant_last_search_';

export function getLastSearch<T = Record<string, unknown>>(key: string): T | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(PREFIX + key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

export function setLastSearch(key: string, data: Record<string, unknown>): void {
  if (typeof window === 'undefined') return;
  try {
    sessionStorage.setItem(PREFIX + key, JSON.stringify(data));
  } catch {
    // quota or other
  }
}
