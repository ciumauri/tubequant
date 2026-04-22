/**
 * Admin: Meta AI (Playwright) — override em platform_settings + .env
 */

import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

export type MetaAiSettingsSource = 'database' | 'environment'

export interface MetaAiPlaywrightSettings {
  meta_ai_playwright_enabled: boolean
  meta_ai_playwright_enabled_source: MetaAiSettingsSource
  meta_ai_storage_state_path: string
  meta_ai_storage_state_path_source: MetaAiSettingsSource
  /** Caminho efectivo (default automático se o campo acima estiver vazio). */
  meta_ai_storage_state_resolved_path: string
  storage_state_file_exists: boolean
  meta_ai_headless: boolean
  meta_ai_base_url: string
  meta_ai_celery_queue: string
  documentation_repo_path: string
}

const base = () => `${getApiBaseUrl()}/api/admin/meta-ai-playwright`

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

export async function getMetaAiPlaywrightSettings(): Promise<MetaAiPlaywrightSettings> {
  return adminFetch<MetaAiPlaywrightSettings>(base())
}

export async function updateMetaAiPlaywrightSettings(params: {
  meta_ai_playwright_enabled: boolean
  meta_ai_storage_state_path: string
}): Promise<MetaAiPlaywrightSettings> {
  return adminFetch<MetaAiPlaywrightSettings>(base(), {
    method: 'PUT',
    body: JSON.stringify({
      meta_ai_playwright_enabled: params.meta_ai_playwright_enabled,
      meta_ai_storage_state_path: params.meta_ai_storage_state_path ?? '',
    }),
  })
}

/** Ficheiro JSON exportado com Playwright após login em meta.ai (ver script no repositório). */
export async function uploadMetaAiPlaywrightStorageState(file: File): Promise<MetaAiPlaywrightSettings> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  const fd = new FormData()
  fd.append('file', file)
  const response = await fetch(`${base()}/storage-state`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
    body: fd,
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
