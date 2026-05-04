/**
 * Admin: visibilidade global de provedores LLM (BYOK) e TTS.
 */

import { getApiBaseUrl, getAuthHeaders } from './config'

export type ProviderCatalogLlmItem = {
  id: string
  display_name: string
  visible: boolean
}

export type ProviderCatalogTtsItem = {
  id: string
  name: string
  visible: boolean
}

export interface ProviderCatalogResponse {
  llm_providers: ProviderCatalogLlmItem[]
  tts_providers: ProviderCatalogTtsItem[]
  hidden_llm_provider_ids: string[]
  hidden_audio_provider_ids: string[]
}

const base = () => `${getApiBaseUrl()}/api/admin/provider-catalog`

async function adminFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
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

export async function getProviderCatalog(): Promise<ProviderCatalogResponse> {
  return adminFetch<ProviderCatalogResponse>(base())
}

export async function updateProviderCatalog(body: {
  hidden_llm_provider_ids: string[]
  hidden_audio_provider_ids: string[]
}): Promise<ProviderCatalogResponse> {
  return adminFetch<ProviderCatalogResponse>(base(), {
    method: 'PUT',
    body: JSON.stringify(body),
  })
}
