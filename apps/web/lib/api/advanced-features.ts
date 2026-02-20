/**
 * Funções de API para as features avançadas.
 */

import { CPMBenchmark, EarningsEstimate, EarningsComparison, DataSourceConfig, ProxyStatus, GrowthProjection, ChannelComparison, TimescaleDBStatus, InfrastructureHealth } from '@tubequant/shared-types'
import { getApiBaseUrl } from './config'

// Auth
async function getAuthHeaders(): Promise<HeadersInit> {
  const token = localStorage.getItem('auth_token')
  return {
    'Content-Type': 'application/json',
    ...(token && { Authorization: `Bearer ${token}` })
  }
}

// Engine de Estimativa Avançada
export async function getEarningsEstimate(channelId: string, countryCode?: string): Promise<EarningsEstimate> {
  const headers = await getAuthHeaders()
  const params = countryCode ? `?country_code=${countryCode}` : ''
  const response = await fetch(`${getApiBaseUrl()}/api/earnings/${channelId}/estimate${params}`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch earnings estimate')
  }
  
  return response.json()
}

export async function getCPMBenchmarks(niche?: string, countryCode?: string): Promise<CPMBenchmark[]> {
  const headers = await getAuthHeaders()
  const params = new URLSearchParams()
  if (niche) params.append('niche', niche)
  if (countryCode) params.append('country_code', countryCode)
  
  const response = await fetch(`${getApiBaseUrl()}/api/earnings/benchmarks?${params}`, {
    headers
  })
  
  if (!response.ok) {
    throw new Error('Failed to fetch CPM benchmarks')
  }
  
  return response.json()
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
