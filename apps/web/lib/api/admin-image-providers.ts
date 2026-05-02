/**
 * Admin: toggles de provedores de imagem (Kit Viral).
 * GET/PUT em /api/admin/image-providers
 */
import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

export type SettingsSource = 'database' | 'environment'

export interface AdminImageProvidersSettings {
  cloudflare_enabled: boolean
  cloudflare_enabled_source: SettingsSource
  gemini_enabled: boolean
  gemini_enabled_source: SettingsSource
}

const base = () => `${getApiBaseUrl()}/api/admin/image-providers`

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

export async function getAdminImageProvidersSettings(): Promise<AdminImageProvidersSettings> {
  return adminFetch<AdminImageProvidersSettings>(base())
}

export async function updateAdminImageProvidersSettings(body: {
  cloudflare_enabled: boolean
  gemini_enabled: boolean
}): Promise<AdminImageProvidersSettings> {
  return adminFetch<AdminImageProvidersSettings>(base(), { method: 'PUT', body: JSON.stringify(body) })
}

