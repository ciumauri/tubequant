'use client'

import { useState, useEffect } from 'react'
import { toast } from '@/lib/utils/toast'
import { EarningsEstimatorForm } from './earnings-estimator-form'
import { EarningsEstimatorResults } from './earnings-estimator-results'
import { EarningsEstimatorBenchmarks } from './earnings-estimator-benchmarks'
import type { CPMBenchmark, EarningsEstimate, EarningsData } from './types'
import {
  getEarningsEstimate as fetchEarningsEstimate,
  getCPMBenchmarksRaw,
  flattenBenchmarksToCPMList,
  type ApiEarningsEstimateResponse,
} from '@/lib/api/advanced-features'
import { parseChannelId } from '@/lib/api/channels'

/** Retorna o valor a enviar à API: ID (UC...), URL channel/UC..., ou URL/handle @nome (o backend resolve). */
function normalizeChannelIdForEarnings(input: string): string | null {
  const trimmed = input.trim()
  if (!trimmed) return null
  if (/^UC[\w-]{22}$/.test(trimmed)) return trimmed
  const fromUrl = trimmed.match(/youtube\.com\/channel\/(UC[\w-]{22})/i)
  if (fromUrl) return fromUrl[1]
  // URL com handle (youtube.com/@CazeTV) ou @handle: envia para o backend resolver
  if (/youtube\.com\/@[\w.-]+/i.test(trimmed) || /^@[\w.-]+$/.test(trimmed)) return trimmed
  const parsed = parseChannelId(trimmed)
  if (parsed && parsed.startsWith('UC')) return parsed
  return null
}

function mapConfidence(api: string): 'high' | 'medium' | 'low' {
  const s = (api || '').toLowerCase()
  if (s === 'alta') return 'high'
  if (s === 'baixa') return 'low'
  return 'medium'
}

function apiEstimateToEarningsEstimate(
  api: ApiEarningsEstimateResponse,
  period: 'monthly' | 'annual'
): EarningsEstimate {
  const isAnnual = period === 'annual'
  const views = api.estimated_monthly_views * (isAnnual ? 12 : 1)
  const earnings = isAnnual ? api.earnings_annual : api.earnings_monthly
  return {
    channel_id: api.channel_id,
    period,
    currency: 'USD',
    estimated_views: Math.round(views),
    earnings: {
      min_usd: earnings.min_usd,
      avg_usd: earnings.avg_usd,
      max_usd: earnings.max_usd,
    },
    cpm: {
      min: api.cpm.min,
      avg: api.cpm.avg,
      max: api.cpm.max,
    },
    confidence: mapConfidence(api.confidence),
    last_updated: new Date().toISOString(),
  }
}

export function EarningsEstimatorPage() {
  const [channelId, setChannelId] = useState('')
  const [countryCode, setCountryCode] = useState('US')
  const [period, setPeriod] = useState<'monthly' | 'annual'>('monthly')
  const [data, setData] = useState<EarningsData>({
    estimate: null,
    benchmarks: [],
    loading: false,
    error: null,
  })

  const loadBenchmarks = async () => {
    try {
      const res = await getCPMBenchmarksRaw()
      const list = flattenBenchmarksToCPMList(res)
      setData((prev) => ({ ...prev, benchmarks: list }))
    } catch (error) {
      console.error('Error loading benchmarks:', error)
      setData((prev) => ({ ...prev, benchmarks: [] }))
    }
  }

  const handleEstimate = async () => {
    const raw = channelId.trim()
    if (!raw) {
      setData((prev) => ({ ...prev, error: 'ID do canal é obrigatório' }))
      return
    }

    const channelIdForApi = normalizeChannelIdForEarnings(raw)
    if (!channelIdForApi) {
      setData((prev) => ({ ...prev, error: 'Informe o ID do canal (UC...) ou a URL do canal do YouTube' }))
      return
    }

    setData((prev) => ({ ...prev, loading: true, error: null }))

    try {
      const periodDays = period === 'annual' ? 365 : 30
      const api = await fetchEarningsEstimate(channelIdForApi, countryCode, periodDays)
      const estimate = apiEstimateToEarningsEstimate(api, period)
      setData((prev) => ({ ...prev, estimate, loading: false }))
      toast.success('Estimativa calculada com sucesso!')
    } catch (error) {
      const errorMessage =
        error instanceof Error ? error.message : 'Erro ao calcular estimativa'
      setData((prev) => ({ ...prev, error: errorMessage, loading: false }))
      toast.error(errorMessage)
    }
  }

  useEffect(() => {
    loadBenchmarks()
  }, [countryCode])

  return (
    <div className="flex min-w-0 flex-col gap-6" data-slot="earnings-estimator-page">
      <div className="grid min-w-0 gap-6 lg:grid-cols-2">
        <EarningsEstimatorForm
          channelId={channelId}
          setChannelId={setChannelId}
          countryCode={countryCode}
          setCountryCode={setCountryCode}
          period={period}
          setPeriod={setPeriod}
          loading={data.loading}
          error={data.error}
          onEstimate={handleEstimate}
        />

        {data.estimate && (
          <EarningsEstimatorResults estimate={data.estimate} />
        )}
      </div>

      {data.benchmarks.length > 0 && (
        <EarningsEstimatorBenchmarks
          benchmarks={data.benchmarks}
          countryCode={countryCode}
        />
      )}
    </div>
  )
}
