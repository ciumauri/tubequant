/**
 * Infraestrutura: TimescaleDB e tendências.
 */
import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

function getAuthHeaders(): HeadersInit {
  const token = getStoredToken()
  const headers: HeadersInit = { 'Content-Type': 'application/json' }
  if (token) headers['Authorization'] = `Bearer ${token}`
  return headers
}

export interface ChannelGrowthTrendsResponse {
  channel_id: string
  period_months: number
  data_points: number
  data: Record<string, unknown>[]
  total_sub_growth?: number
  total_view_growth?: number
  error?: string
}

export async function getChannelTimescaleTrends(
  channelId: string,
  months: number = 3
): Promise<ChannelGrowthTrendsResponse> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/infrastructure/timescaledb/channel/${encodeURIComponent(channelId)}/trends?months=${months}`,
    { headers: getAuthHeaders() }
  )
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Tendências indisponíveis')
  }
  return res.json()
}
