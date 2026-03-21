/**
 * API: modelagem 1:1 (Map-Reduce) a partir de transcrição com timestamps.
 * @see POST /api/script-modeling/mirror
 */
import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';
import { ApiAuthError } from './dashboard';

export interface TranscriptSegmentIn {
  start: number;
  end: number;
  text: string;
}

export interface MirrorModelingRequest {
  segments: TranscriptSegmentIn[];
  niche: string;
  subniche: string;
  topic: string;
  idea_description?: string | null;
  /** Janela temporal por chunk em segundos (padrão 120). */
  interval_seconds?: number;
  density_tolerance?: number;
  max_retries_per_chunk?: number;
  provider?: string | null;
  model?: string | null;
}

export interface ChunkOut {
  sequence_index: number;
  start_sec: number;
  end_sec: number;
  word_count_orig: number;
  word_count_gen: number | null;
  attempts: number;
  is_validated: boolean;
}

export interface MirrorModelingResponse {
  final_script: string;
  total_duration_sec: number;
  original_wpm: number;
  target_word_count: number;
  final_word_count: number;
  status: string;
  warnings: string[];
  chunks: ChunkOut[];
}

function getAuthHeaders(): HeadersInit {
  const token = getStoredToken();
  const headers: HeadersInit = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

/**
 * Executa o pipeline de espelhamento (várias chamadas LLM — pode demorar em vídeos longos).
 * Preferir job assíncrono no backend quando exposto ao usuário final.
 */
export async function runMirrorModeling(
  body: MirrorModelingRequest
): Promise<MirrorModelingResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/script-modeling/mirror`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(body),
  });

  if (response.status === 401) {
    throw new ApiAuthError(
      'Sessão expirada ou token inválido. Faça login novamente.',
      401
    );
  }

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const err = await response.json();
      detail = typeof err?.detail === 'string' ? err.detail : JSON.stringify(err);
    } catch {
      /* ignore */
    }
    throw new Error(detail || `Erro ${response.status}`);
  }

  return response.json() as Promise<MirrorModelingResponse>;
}
