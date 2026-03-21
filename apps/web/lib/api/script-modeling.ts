/**
 * Cliente da API de modelagem 1:1 (Map-Reduce) com segmentos `{ start, end, text }`.
 * Não há UI de colagem no produto: uso futuro quando o backend obtiver transcrição
 * automaticamente (ex.: vídeo de referência). @see POST /api/script-modeling/mirror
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
/**
 * Aceita JSON colado (Whisper / lista): `[{ "start", "end", "text" }, ...]`
 * ou `{ "segments": [...] }`.
 */
export function parseTranscriptSegmentsJson(
  jsonText: string
):
  | { ok: true; segments: TranscriptSegmentIn[] }
  | { ok: false; error: string } {
  const trimmed = jsonText.trim();
  if (!trimmed) {
    return { ok: false, error: 'JSON vazio.' };
  }
  let data: unknown;
  try {
    data = JSON.parse(trimmed);
  } catch {
    return { ok: false, error: 'JSON inválido.' };
  }

  let rows: unknown[] | null = null;
  if (Array.isArray(data)) {
    rows = data;
  } else if (data && typeof data === 'object') {
    const o = data as Record<string, unknown>;
    if (Array.isArray(o.segments)) {
      rows = o.segments;
    } else if (
      o.result &&
      typeof o.result === 'object' &&
      Array.isArray((o.result as { segments?: unknown[] }).segments)
    ) {
      rows = (o.result as { segments: unknown[] }).segments;
    }
  }
  if (!rows) {
    return {
      ok: false,
      error: 'Esperado um array de segmentos ou um objeto com "segments".',
    };
  }

  const segments: TranscriptSegmentIn[] = [];
  for (const row of rows) {
    if (!row || typeof row !== 'object') continue;
    const r = row as Record<string, unknown>;
    const start = Number(r.start ?? 0);
    const end = Number(r.end ?? start);
    const text = String(r.text ?? '').trim();
    if (!text && end <= start) continue;
    segments.push({ start, end, text });
  }
  if (segments.length === 0) {
    return {
      ok: false,
      error: 'Nenhum segmento válido (campos start, end, text).',
    };
  }
  return { ok: true, segments };
}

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
