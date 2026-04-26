/**
 * Admin: pipeline stock (B-roll) — GET/PUT /api/admin/stock-video-pipeline
 */

import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';

export type BrollMode = 'api' | 'scraper' | 'both';

/** Orientação alvo dos clipes de stock (APIs + scrapers). */
export type StockClipAspect = 'match_output' | 'landscape' | 'portrait';

export interface StockVideoPipelineSettings {
  pexels_enabled: boolean;
  pixabay_enabled: boolean;
  vecteezy_enabled: boolean;
  stock_broll_ai_only: boolean;
  /** Onde obter B-roll: só APIs, só Mixkit, ou ambos (APIs primeiro, Mixkit em fallback). */
  broll_mode: BrollMode;
  /** Padrão: alinhar à resolução do render; landscape/portrait forçam 16:9 / 9:16. */
  stock_clip_aspect: StockClipAspect;
  stock_clip_aspect_note?: string;
  mixkit_enabled: boolean;
  /** IDs de sítios *scraper* activos (hoje: `mixkit`), pela ordem de tentativa. */
  scraper_enabled_sources: string[];
  /** Rótulos para checkboxes; novas entradas quando o backend tiver novos scrapers. */
  scraper_source_catalog?: Array<Record<string, string>>;
  /** Valor do interruptor (BD ou, se vazio, espelha .env). */
  scraper_broll_enabled: boolean;
  scraper_broll_enabled_effective: boolean;
  scraper_broll_source: 'database' | 'environment';
  broll_priority_note: string;
  /** Em modo só-vídeo-IA, quais destas fontes entram na rotação (Pixabay e/ou Vecteezy). */
  ai_only_stock_sources: ('pixabay' | 'vecteezy')[];
  vecteezy_account_id: string;
  /** Valores efetivos (merge); só admin. */
  pexels_api_key: string;
  pixabay_api_key: string;
  vecteezy_api_key: string;
  /** Credencial definida (chave/ID), mesmo com a fonte desligada no painel */
  pexels_configured: boolean;
  pixabay_configured: boolean;
  vecteezy_configured: boolean;
  /** Pelo menos uma fonte utilizável no runtime (inclui modo só-IA com Pixabay/Vecteezy implícitos) */
  any_source_configured: boolean;
  pexels_api_key_set_in_db: boolean;
  pixabay_api_key_set_in_db: boolean;
  vecteezy_api_key_set_in_db: boolean;
  vecteezy_account_id_set_in_db: boolean;
  documentation_repo_path: string;
  worker_script: string;
  docker_compose_service: string;
  kit_viral_note: string;
}

/** Alias para código legado */
export type StockVideoPipelineInfo = StockVideoPipelineSettings;

export type StockVideoProvidersPatch = {
  pexels_enabled?: boolean;
  pixabay_enabled?: boolean;
  vecteezy_enabled?: boolean;
  stock_broll_ai_only?: boolean;
  broll_mode?: BrollMode;
  stock_clip_aspect?: StockClipAspect;
  mixkit_enabled?: boolean;
  scraper_enabled_sources?: string[];
  scraper_broll_enabled?: boolean;
  ai_only_stock_sources?: ('pixabay' | 'vecteezy')[];
  pexels_api_key?: string;
  pixabay_api_key?: string;
  vecteezy_api_key?: string;
  vecteezy_account_id?: string;
};

async function parseError(response: Response): Promise<string> {
  let message = response.statusText;
  try {
    const data = await response.json();
    message = typeof data.detail === 'string' ? data.detail : message;
  } catch {
    // ignore
  }
  return message;
}

export async function getStockVideoPipelineInfo(): Promise<StockVideoPipelineSettings> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/admin/stock-video-pipeline`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function updateStockVideoPipelineSettings(
  patch: StockVideoProvidersPatch
): Promise<StockVideoPipelineSettings> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/admin/stock-video-pipeline`, {
    method: 'PUT',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(patch),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}
