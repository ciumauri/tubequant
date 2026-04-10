/**
 * Admin: integração RunPod + URL pública (webhook). Valores no banco sobrescrevem o .env.
 */

import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

export interface VideoRunpodIntegration {
  api_public_base_url: string
  runpod_serverless_endpoint_id: string
  runpod_pod_template_id: string
  runpod_rest_base_url: string
  runpod_serverless_api_base_url: string
  runpod_pod_render_path: string
  runpod_pod_http_port: number | null
  runpod_pod_poll_interval_seconds: number | null
  runpod_pod_startup_timeout_seconds: number | null
  runpod_api_key_configured: boolean
  video_runpod_webhook_secret_configured: boolean
}

export type VideoRunpodIntegrationPatch = {
  api_public_base_url?: string | null
  runpod_serverless_endpoint_id?: string | null
  runpod_pod_template_id?: string | null
  runpod_rest_base_url?: string | null
  runpod_serverless_api_base_url?: string | null
  runpod_pod_render_path?: string | null
  runpod_pod_http_port?: number | null
  runpod_pod_poll_interval_seconds?: number | null
  runpod_pod_startup_timeout_seconds?: number | null
  runpod_api_key?: string | null
  video_runpod_webhook_secret?: string | null
}

const url = () => `${getApiBaseUrl()}/api/admin/video-runpod-integration`

async function adminFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  const res = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      ...options.headers,
    },
  })
  if (!res.ok) {
    let message = res.statusText
    try {
      const data = await res.json()
      message = typeof data.detail === 'string' ? data.detail : data.message || message
    } catch {
      // ignore
    }
    throw new Error(message)
  }
  return res.json()
}

export async function getVideoRunpodIntegration(): Promise<VideoRunpodIntegration> {
  return adminFetch<VideoRunpodIntegration>(url())
}

export async function updateVideoRunpodIntegration(
  patch: VideoRunpodIntegrationPatch
): Promise<VideoRunpodIntegration> {
  return adminFetch<VideoRunpodIntegration>(url(), {
    method: 'PUT',
    body: JSON.stringify(patch),
  })
}

export async function clearVideoRunpodIntegration(): Promise<VideoRunpodIntegration> {
  return adminFetch<VideoRunpodIntegration>(url(), { method: 'DELETE' })
}
