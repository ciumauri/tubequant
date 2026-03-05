/**
 * Funções de API para as features avançadas.
 */

import { CPMBenchmark, EarningsEstimate, EarningsComparison, DataSourceConfig, ProxyStatus, GrowthProjection, ChannelComparison, TimescaleDBStatus, InfrastructureHealth } from '@tubequant/shared-types'
import { getApiBaseUrl } from './config'

// Auth (mesmo key do restante do app: access_token)
async function getAuthHeaders(): Promise<HeadersInit> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : null
  return {
    'Content-Type': 'application/json',
    ...(token && { Authorization: `Bearer ${token}` })
  }
}

// Resposta bruta da API de estimate (backend)
export interface ApiEarningsEstimateResponse {
  channel_id: string
  period_days: number
  estimated_monthly_views: number
  cpm: { min: number; max: number; avg: number; country_code?: string }
  earnings_monthly: { min_usd: number; max_usd: number; avg_usd: number }
  earnings_annual: { min_usd: number; max_usd: number; avg_usd: number }
  confidence: string
}

// Resposta bruta da API de benchmarks (backend)
interface ApiBenchmarksByNiche {
  countries: Array<{ country: string; cpm_avg: number }>
  cpm_min: number
  cpm_max: number
  cpm_global_avg: number
  country_count?: number
}

export interface ApiBenchmarksResponse {
  benchmarks: Record<string, ApiBenchmarksByNiche>
  generated_at?: string
}

// Engine de Estimativa Avançada
export async function getEarningsEstimate(
  channelId: string,
  countryCode?: string,
  periodDays: number = 30
): Promise<ApiEarningsEstimateResponse> {
  const headers = await getAuthHeaders()
  const params = new URLSearchParams()
  params.set('channel_id', channelId)
  if (countryCode) params.set('country_code', countryCode)
  params.set('period_days', String(periodDays))
  const response = await fetch(
    `${getApiBaseUrl()}/api/earnings/estimate?${params}`,
    { headers }
  )

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Falha ao buscar estimativa de ganhos')
  }

  return response.json()
}

export async function getCPMBenchmarksRaw(): Promise<ApiBenchmarksResponse> {
  const fallback: ApiBenchmarksResponse = { benchmarks: {}, generated_at: new Date().toISOString() }
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/earnings/benchmarks`, {
    headers
  })

  if (!response.ok) {
    if (typeof window !== 'undefined' && process.env.NODE_ENV === 'development') {
      console.warn('Falha ao buscar benchmarks de CPM:', response.status, await response.text().catch(() => ''))
    }
    return fallback
  }

  try {
    return await response.json()
  } catch {
    return fallback
  }
}

/** Converte a resposta da API de benchmarks em lista plana para a UI. */
export function flattenBenchmarksToCPMList(res: ApiBenchmarksResponse): CPMBenchmark[] {
  const list: CPMBenchmark[] = []
  for (const [niche, data] of Object.entries(res.benchmarks || {})) {
    const { countries = [], cpm_min, cpm_max } = data
    if (countries.length === 0) {
      const avg = data.cpm_global_avg ?? (cpm_min + cpm_max) / 2
      list.push({
        niche,
        country_code: 'US',
        cpm_min,
        cpm_avg: avg,
        cpm_max,
        confidence_level: 'medium'
      })
      continue
    }
    for (const c of countries) {
      list.push({
        niche,
        country_code: c.country?.toUpperCase() ?? 'US',
        cpm_min,
        cpm_avg: c.cpm_avg,
        cpm_max,
        confidence_level: 'medium'
      })
    }
  }
  return list
}

export async function getCPMBenchmarks(niche?: string, countryCode?: string): Promise<CPMBenchmark[]> {
  const res = await getCPMBenchmarksRaw()
  let list = flattenBenchmarksToCPMList(res)
  if (niche) list = list.filter((b) => b.niche.toLowerCase() === niche.toLowerCase())
  if (countryCode) list = list.filter((b) => b.country_code === countryCode)
  return list
}

export async function getTopChannels(limit: number = 10): Promise<Array<{ channel: any; earnings: EarningsEstimate }>> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/earnings/top-channels?limit=${limit}`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch top channels')
  }
  
  return response.json()
}

export async function getBulkEarningsEstimates(channelIds: string[]): Promise<{ channel_id: string; earnings: EarningsEstimate }[]> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/earnings/bulk-estimate`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ channel_ids: channelIds })
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch bulk earnings estimates')
  }
  
  return response.json()
}

export async function getChannelEarningsComparison(channel1Id: string, channel2Id: string): Promise<EarningsComparison> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/earnings/comparison/${channel1Id}/${channel2Id}`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch channel comparison')
  }
  
  return response.json()
}

// Scraping & Dados Híbridos
export async function getDataSourceConfig(): Promise<DataSourceConfig> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/hybrid-data/config`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch data source config')
  }
  
  return response.json()
}

export async function updateDataSourceConfig(config: Partial<DataSourceConfig>): Promise<DataSourceConfig> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/hybrid-data/config`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(config)
  })
  
  if (!response.ok) {
    throw new Error('Failed to update data source config')
  }
  
  return response.json()
}

export async function testDataSource(source: 'youtube_api' | 'ytdlp' | 'playwright'): Promise<{ status: string; message?: string }> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/hybrid-data/test/${source}`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to test data source')
  }
  
  return response.json()
}

// Sistema de Benchmarking
export async function getGrowthProjection(channelId: string, targetSubscribers?: number): Promise<GrowthProjection> {
  const headers = await getAuthHeaders()
  const params = targetSubscribers ? `?target_subscribers=${targetSubscribers}` : ''
  const response = await fetch(`${getApiBaseUrl()}/api/growth-projection/${channelId}/project${params}`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch growth projection')
  }
  
  return response.json()
}

export async function getChannelComparison(channel1Id: string, channel2Id: string, periodDays: number = 30): Promise<ChannelComparison> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/channels/compare/${channel1Id}/${channel2Id}?period_days=${periodDays}`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch channel comparison')
  }
  
  return response.json()
}

// Infraestrutura
export async function getProxyStatus(): Promise<ProxyStatus> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/infrastructure/proxy/status`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch proxy status')
  }
  
  return response.json()
}

export async function testProxies(): Promise<{ status: string; results: any[] }> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/infrastructure/proxy/test`, {
    method: 'POST',
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to test proxies')
  }
  
  return response.json()
}

export async function getTimescaleDBStatus(): Promise<TimescaleDBStatus> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/infrastructure/timescaledb/status`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch TimescaleDB status')
  }
  
  return response.json()
}

export async function setupTimescaleDB(): Promise<{ status: string; message?: string }> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/infrastructure/timescaledb/setup`, {
    method: 'POST',
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to setup TimescaleDB')
  }
  
  return response.json()
}

export async function getChannelTrends(channelId: string, days: number = 30): Promise<any> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/infrastructure/timescaledb/channel/${channelId}/trends?days=${days}`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch channel trends')
  }
  
  return response.json()
}

export async function getVideoPerformance(videoId: string): Promise<any> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/infrastructure/timescaledb/video/${videoId}/performance`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch video performance')
  }
  
  return response.json()
}

export async function getInfrastructureHealth(): Promise<InfrastructureHealth> {
  const headers = await getAuthHeaders()
  const response = await fetch(`${getApiBaseUrl()}/api/infrastructure/health`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch infrastructure health')
  }
  
  return response.json()
}
