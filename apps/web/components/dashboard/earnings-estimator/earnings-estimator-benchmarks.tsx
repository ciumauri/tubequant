'use client'

import { Info } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import type { CPMBenchmark } from './types'
import { getConfidenceColor, getConfidenceText } from './types'
import { EARNINGS_COUNTRIES } from './types'
import { EARNINGS_NICHES } from './types'

interface EarningsEstimatorBenchmarksProps {
  benchmarks: CPMBenchmark[]
  countryCode: string
}

function getBenchmarkForNiche(
  benchmarks: CPMBenchmark[],
  niche: string,
  countryCode: string
): CPMBenchmark | undefined {
  return benchmarks.find(
    (b) =>
      b.niche.toLowerCase() === niche.toLowerCase() &&
      b.country_code === countryCode
  )
}

export function EarningsEstimatorBenchmarks({
  benchmarks,
  countryCode,
}: EarningsEstimatorBenchmarksProps) {
  useLocale()
  if (benchmarks.length === 0) return null

  const countryName = EARNINGS_COUNTRIES.find((c) => c.code === countryCode)?.name ?? countryCode

  return (
    <div
      className="min-w-0 rounded-2xl border border-border bg-surface-raised p-4 shadow-sm transition-all duration-200 sm:p-5 sm:shadow-md hover:border-brand/15 hover:shadow-lg"
      style={{ width: '100%' }}
      data-slot="earnings-estimator-benchmarks"
    >
      <div className="flex items-center gap-2.5">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
          <Info className="size-4 text-brand" />
        </div>
        <h3 className="text-base font-semibold tracking-tight text-foreground sm:text-lg">
          Benchmarks de CPM — {countryName}
        </h3>
      </div>
      <div className="mt-4 w-full space-y-3">
        {EARNINGS_NICHES.map((niche) => {
          const benchmark = getBenchmarkForNiche(benchmarks, niche, countryCode)
          if (!benchmark) return null

          return (
            <div
              key={niche}
              className="flex w-full min-w-0 flex-col gap-3 rounded-lg border border-border bg-surface/50 px-3 py-3 transition-colors hover:bg-surface/70 sm:flex-row sm:items-center sm:gap-6 sm:px-5 sm:py-4"
            >
              <span className="w-28 shrink-0 font-medium capitalize text-foreground sm:w-36">
                {niche}
              </span>
              {/* No desktop: ocupa o resto da linha e distribui Mínimo, Médio, Máximo e Média */}
              <div className="grid min-w-0 flex-1 grid-cols-3 gap-x-4 gap-y-2 sm:grid-cols-[1fr_1fr_1fr_auto] sm:gap-x-6 sm:gap-y-0">
                <div className="flex flex-col gap-0.5 text-left sm:text-center">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground sm:text-xs sm:normal-case sm:tracking-normal">
                    {t('pages.earnings.min', 'Mínimo')}
                  </div>
                  <div className="font-semibold tabular-nums text-emerald-600 dark:text-emerald-400">
                    ${benchmark.cpm_min.toFixed(2)}
                  </div>
                </div>
                <div className="flex flex-col gap-0.5 text-left sm:text-center">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground sm:text-xs sm:normal-case sm:tracking-normal">
                    {t('pages.earnings.avg', 'Médio')}
                  </div>
                  <div className="font-semibold tabular-nums text-brand">
                    ${benchmark.cpm_avg.toFixed(2)}
                  </div>
                </div>
                <div className="flex flex-col gap-0.5 text-left sm:text-center">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground sm:text-xs sm:normal-case sm:tracking-normal">
                    {t('pages.earnings.max', 'Máximo')}
                  </div>
                  <div className="font-semibold tabular-nums text-blue-600 dark:text-blue-400">
                    ${benchmark.cpm_max.toFixed(2)}
                  </div>
                </div>
                <span
                  className={`col-span-3 flex w-fit items-center justify-center sm:col-span-1 sm:justify-end rounded-full border px-3 py-1.5 text-xs ${getConfidenceColor(benchmark.confidence_level)}`}
                >
                  {getConfidenceText(benchmark.confidence_level)}
                </span>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
