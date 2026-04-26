/**
 * API de estimativa de ganhos e benchmarks.
 */
import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

function getAuthHeaders(): HeadersInit {
  const token = getStoredToken()
  const headers: HeadersInit = { 'Content-Type': 'application/json' }
  if (token) headers['Authorization'] = `Bearer ${token}`
  return headers
}

export interface CpmBenchmarksResponse {
  benchmarks: Record<string, number | string | null>
  generated_at: string
}

export async function getCpmBenchmarks(): Promise<CpmBenchmarksResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/earnings/benchmarks`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao carregar benchmarks')
  }
  return res.json()
}
