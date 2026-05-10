'use client'

import { getApiBaseUrl, getAuthHeaders } from './config'

/** Normaliza código de idioma (Noiz.ai / filtros no Kit Viral). */
export function normalizeNoizLang(code: string | undefined | null): string {
  if (code == null) return ''
  const s = String(code).trim()
  if (!s) return ''
  return s.toLowerCase().replace(/_/g, '-')
}

export interface AudioProviderVoice {
  id: string
  name: string
  free?: boolean
  /** Kokoro: `p` | `a` | `b` — combinar com `lang_code` do pipeline */
  lang_hint?: string
  /** Noiz.ai: idioma reportado pela API ou inferido (labels / nome). */
  language?: string
  /** AWS Polly: LanguageCode / nome / motores suportados (DescribeVoices). */
  language_code?: string
  language_name?: string | null
  supported_engines?: string[]
}

export interface AudioProviderModel {
  id: string
  name: string
  free?: boolean
}

export interface AudioProviderEngine {
  id: string
  name: string
}

export interface AudioProvider {
  id: string
  name: string
  docs?: string
  voices?: AudioProviderVoice[]
  /** Noiz.ai / AWS Polly: catálogo completo via endpoint dedicado com a config BYOK. */
  voices_dynamic?: boolean
  models?: AudioProviderModel[]
  engines?: AudioProviderEngine[]
  /** Kokoro: opções de idioma do pipeline (lang_code). */
  languages?: { id: string; name: string }[]
}

export interface NoizVoiceCatalogItem {
  id: string
  name: string
  type?: string
  labels?: string
  language?: string
}

export interface PollyVoiceCatalogItem {
  id: string
  name: string
  language_code?: string
  language_name?: string | null
  gender?: string | null
  supported_engines?: string[]
}

export interface ListProvidersResponse {
  providers: AudioProvider[]
}

export interface AudioConfig {
  id: string
  provider_id: string
  display_name: string
  voice_id?: string
  voice_settings: Record<string, unknown>
  custom_settings: Record<string, unknown>
  last_used_at?: string
  created_at?: string
  is_enabled: boolean
  is_primary: boolean
}

export interface AudioConfigWithCredentials extends AudioConfig {
  credentials: Record<string, unknown>
}

/** Item por beat na narração segmentada (TTS + duração medida). */
export interface NarrationSegmentResultItem {
  index: number
  file_path?: string
  duration_sec?: number
  status: string
  timestamp_ref?: string
  error?: string
  download_url?: string
}

export interface GenerateNarrationResponse {
  file_path: string
  download_url: string
  provider: string
  /** Modo segmentado: alguns beats falharam, outros entregaram áudio. */
  partial_success?: boolean
  /** Beats cujo TTS falhou; vazio se todos OK. */
  failed_indices?: number[]
  segment_errors?: { index: number; message: string }[]
  segments?: NarrationSegmentResultItem[]
}

export interface GenerateNarrationAsyncResponse {
  task_id: string
  message?: string
  status_url: string
}

export interface NarrationStatusResponse {
  task_id: string
  status: 'pending' | 'processing' | 'completed' | 'failed'
  progress: number
  total_chunks?: number
  current_step?: string
  result_path?: string
  download_url?: string
  error_message?: string
  /** Presente quando o resultado veio do modo segmentado (payload persistido). */
  partial_success?: boolean
  /** Índices dos beats com falha; permite ícone de alerta sem filtrar segment_results. */
  failed_indices?: number[]
  segment_results?: NarrationSegmentResultItem[]
}

export async function listAudioProviders(): Promise<ListProvidersResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/providers`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao listar provedores de áudio')
  return res.json()
}

/** Vozes built-in + custom da conta Noiz (API paginada). Requer config noiz_ai do utilizador. */
export async function listNoizVoices(configId: string): Promise<{
  voices: NoizVoiceCatalogItem[]
  total: number
}> {
  const q = new URLSearchParams({ config_id: configId })
  const res = await fetch(`${getApiBaseUrl()}/api/audio/noiz/voices?${q.toString()}`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || 'Erro ao listar vozes Noiz.ai')
  }
  return res.json()
}

/** Vozes da região AWS Polly (DescribeVoices). Requer config aws_polly com credenciais. */
export async function listPollyVoices(configId: string): Promise<{
  voices: PollyVoiceCatalogItem[]
  engines: AudioProviderEngine[]
  total: number
}> {
  const q = new URLSearchParams({ config_id: configId })
  const res = await fetch(`${getApiBaseUrl()}/api/audio/polly/voices?${q.toString()}`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || 'Erro ao listar vozes AWS Polly')
  }
  return res.json()
}

export async function listAudioConfigs(): Promise<AudioConfig[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/configs`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao listar configs de áudio')
  return res.json()
}

export async function createAudioConfig(body: {
  provider_id: string
  display_name?: string
  credentials: Record<string, unknown>
  voice_id?: string
  voice_settings?: Record<string, unknown>
}): Promise<AudioConfig> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/configs`, {
    method: 'POST',
    headers: { ...getAuthHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || 'Erro ao criar config')
  }
  return res.json()
}

export async function updateAudioConfig(
  configId: string,
  body: {
    display_name?: string
    credentials?: Record<string, unknown>
    voice_id?: string
    voice_settings?: Record<string, unknown>
  }
): Promise<AudioConfig> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/configs/${configId}`, {
    method: 'PUT',
    headers: { ...getAuthHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || 'Erro ao atualizar config')
  }
  return res.json()
}

export async function getAudioConfigCredentials(configId: string): Promise<AudioConfigWithCredentials> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/configs/${configId}/credentials`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao obter credenciais')
  return res.json()
}

export async function deleteAudioConfig(configId: string): Promise<void> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/configs/${configId}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || 'Erro ao excluir config')
  }
}

export async function toggleAudioConfig(configId: string): Promise<{ id: string; is_enabled: boolean }> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/configs/${configId}/toggle`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao alternar config')
  return res.json()
}

export async function testAudioGeneration(body: {
  provider_id: string
  credentials: Record<string, unknown>
  voice_id: string
  model_id?: string
  voice_settings?: Record<string, unknown>
}): Promise<GenerateNarrationResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/test-audio`, {
    method: 'POST',
    headers: { ...getAuthHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || 'Erro ao gerar áudio de teste')
  }
  return res.json()
}

export async function testAudioConnection(
  providerId: string,
  credentials: Record<string, unknown>
): Promise<{ success: boolean; message: string; debug?: { status: number; body_preview: string; used_proxy: boolean } }> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/test-connection`, {
    method: 'POST',
    headers: { ...getAuthHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify({ provider_id: providerId, credentials }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || 'Erro ao testar conexão')
  }
  return res.json()
}

export async function setPrimaryAudioConfig(configId: string): Promise<{ id: string; is_primary: boolean }> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/configs/${configId}/set-primary`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao definir config primária')
  return res.json()
}

export async function generateNarration(body: {
  text: string
  project_id?: string
  config_id?: string
  voice_id?: string
  model_id?: string
  voice_settings?: Record<string, unknown>
}): Promise<GenerateNarrationResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/generate-narration`, {
    method: 'POST',
    headers: {
      ...getAuthHeaders(),
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || `Erro ${res.status}`)
  }
  return res.json()
}

/** Dispara geração de narração em background; retorna task_id para polling. */
export async function generateNarrationAsync(body: {
  text: string
  project_id?: string
  config_id?: string
  voice_id?: string
  model_id?: string
  voice_settings?: Record<string, unknown>
}): Promise<GenerateNarrationAsyncResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/generate-narration-async`, {
    method: 'POST',
    headers: {
      ...getAuthHeaders(),
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || `Erro ${res.status}`)
  }
  return res.json()
}

/** Consulta status da tarefa de narração assíncrona (para barra de progresso). */
export async function getNarrationStatus(taskId: string): Promise<NarrationStatusResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/audio/status/${taskId}`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || `Erro ${res.status}`)
  }
  return res.json()
}

/** Retorna URL absoluta para o áudio (requer auth no fetch). */
export function getAudioDownloadUrl(downloadUrl: string): string {
  const base = getApiBaseUrl().replace(/\/$/, '')
  const path = downloadUrl.startsWith('/') ? downloadUrl : `/${downloadUrl}`
  return `${base}${path}`
}

/** Busca o áudio com auth e retorna blob URL para uso em <audio src>. */
export async function fetchAudioAsBlobUrl(downloadUrl: string): Promise<string> {
  const url = getAudioDownloadUrl(downloadUrl)
  const res = await fetch(url, { headers: getAuthHeaders() })
  if (!res.ok) {
    const e = new Error('Erro ao carregar áudio') as Error & { status?: number }
    e.status = res.status
    throw e
  }
  const blob = await res.blob()
  return URL.createObjectURL(blob)
}
