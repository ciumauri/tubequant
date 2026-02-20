'use client'

import { useState, useEffect } from 'react'
import { DollarSign } from 'lucide-react'
import { toast } from '@/lib/utils/toast'
import {
  EarningsEstimatorForm,
  EarningsEstimatorResults,
  EarningsEstimatorBenchmarks,
  type CPMBenchmark,
  type EarningsEstimate,
  type EarningsData,
} from '@/components/dashboard/earnings-estimator'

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
      const mockBenchmarks: CPMBenchmark[] = [
        {
          niche: 'financas',
          country_code: countryCode,
          cpm_min: 15.0,
          cpm_avg: 25.0,
          cpm_max: 35.0,
          confidence_level: 'high',
        },
        {
          niche: 'tecnologia',
          country_code: countryCode,
          cpm_min: 8.0,
          cpm_avg: 15.0,
          cpm_max: 22.0,
          confidence_level: 'medium',
        },
      ]
      setData((prev) => ({ ...prev, benchmarks: mockBenchmarks }))
    } catch (error) {
      console.error('Error loading benchmarks:', error)
    }
  }

  const handleEstimate = async () => {
    if (!channelId.trim()) {
      setData((prev) => ({ ...prev, error: 'ID do canal é obrigatório' }))
      return
    }

    setData((prev) => ({ ...prev, loading: true, error: null }))

    try {
      const mockEstimate: EarningsEstimate = {
        channel_id: channelId,
        period,
        currency: 'USD',
        estimated_views: 1000000,
        earnings: {
          min_usd: 15000,
          avg_usd: 25000,
          max_usd: 35000,
        },
        cpm: {
          min: 15.0,
          avg: 25.0,
          max: 35.0,
        },
        confidence: 'high',
        last_updated: new Date().toISOString(),
      }

      setData((prev) => ({ ...prev, estimate: mockEstimate, loading: false }))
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
    <div className="min-w-0 space-y-6" data-slot="earnings-estimator-page">
      <div className="flex min-w-0 items-center gap-2">
        <DollarSign className="size-5 shrink-0 text-brand" />
        <h1 className="truncate text-lg font-semibold text-foreground md:text-xl">
          Estimativa de Ganhos Avançada
        </h1>
      </div>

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
