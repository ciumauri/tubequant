/**
 * Admin: estratégia de renderização de vídeo (CPU local vs RunPod).
 * GET/PUT em /api/admin/video-render-settings
 */

import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

export type VideoRenderStrategy =
  | 'local'
  | 'local_stock'
  | 'local_stock_hybrid'
  | 'runpod_serverless'
  | 'runpod_pod'

export type VideoRenderSettingsSource = 'database' | 'environment'

export interface VideoRenderSettings {
  video_render_strategy: VideoRenderStrategy
  source: VideoRenderSettingsSource
  embed_subtitles: boolean
  embed_subtitles_source: VideoRenderSettingsSource
}

const base = () => `${getApiBaseUrl()}/api/admin/video-render-settings`

async function adminFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      ...options.headers,
    },
  })
  if (!response.ok) {
    let message = response.statusText
    try {
      const data = await response.json()
      message = typeof data.detail === 'string' ? data.detail : data.message || message
    } catch {
      // ignore
    }
    throw new Error(message)
  }
  return response.json()
}

export async function getVideoRenderSettings(): Promise<VideoRenderSettings> {
  return adminFetch<VideoRenderSettings>(base())
}

export async function updateVideoRenderSettings(
  video_render_strategy: VideoRenderStrategy,
  embed_subtitles: boolean
): Promise<VideoRenderSettings> {
  return adminFetch<VideoRenderSettings>(base(), {
    method: 'PUT',
    body: JSON.stringify({ video_render_strategy, embed_subtitles }),
  })
}
