/**
 * API functions for hybrid data configuration
 * Handles YouTube API, yt-dlp, and Playwright sources
 */

import { getApiBaseUrl, getAuthHeaders } from './config'

export interface YouTubeAPIConfig {
  enabled: boolean
  api_key?: string
  quota_limit: number
  priority: number
}

export interface YTDLPConfig {
  enabled: boolean
  use_proxy: boolean
  priority: number
}

export interface PlaywrightConfig {
  enabled: boolean
  use_proxy: boolean
  priority: number
}

export interface SunoAPIConfig {
  enabled: boolean
  api_key?: string
}

export type AudioProviderId = 'elevenlabs' | 'aws_polly' | 'noiz_ai' | 'kokoro'

export interface AudioAPIConfig {
  enabled: boolean
  provider?: AudioProviderId
  voice_id?: string
  /** Ex.: ElevenLabs (números), Kokoro (lang_code string + speed). */
  voice_settings?: Record<string, string | number>
  provider_config?: {
    elevenlabs?: { api_key?: string }
    aws_polly?: { access_key?: string; secret_key?: string; region?: string }
    noiz_ai?: { api_key?: string }
    kokoro?: { device?: string }
  }
}

export interface HybridConfig {
  youtube_api: YouTubeAPIConfig
  ytdlp: YTDLPConfig
  playwright: PlaywrightConfig
  suno_api: SunoAPIConfig
  audio_api?: AudioAPIConfig
}

export interface SourceStatus {
  status: string // "active", "disabled", "error", "testing"
  message: string
  details?: Record<string, any>
}

export interface SourcesStatus {
  youtube_api: SourceStatus
  ytdlp: SourceStatus
  playwright: SourceStatus
}

export async function getHybridConfig(): Promise<HybridConfig> {
  const res = await fetch(`${getApiBaseUrl()}/api/hybrid-config/config`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao carregar configuração')
  return res.json()
}

export async function saveHybridConfig(config: HybridConfig): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${getApiBaseUrl()}/api/hybrid-config/config`, {
    method: 'POST',
    headers: {
      ...getAuthHeaders(),
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(config),
  })
  if (!res.ok) throw new Error('Erro ao salvar configuração')
  return res.json()
}

export async function testDataSource(source: 'youtube_api' | 'ytdlp' | 'playwright'): Promise<SourceStatus> {
  const res = await fetch(`${getApiBaseUrl()}/api/hybrid-config/test/${source}`, {
    method: 'POST',
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error(`Erro ao testar ${source}`)
  return res.json()
}

export async function getSourcesStatus(): Promise<SourcesStatus> {
  const res = await fetch(`${getApiBaseUrl()}/api/hybrid-config/status`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao carregar status das fontes')
  return res.json()
}
