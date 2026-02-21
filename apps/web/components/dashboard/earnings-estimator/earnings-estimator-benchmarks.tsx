'use client'

import { Info } from 'lucide-react'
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
  if (benchmarks.length === 0) return null

  const countryName = EARNINGS_COUNTRIES.find((c) => c.code === countryCode)?.name ?? countryCode

  return (
    <div
      className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20"
      data-slot="earnings-estimator-benchmarks"
    >
      <div className="flex items-center gap-2">
        <Info className="size-5 text-brand" />
        <h3 className="font-semibold text-foreground">
          Benchmarks de CPM — {countryName}
        </h3>
      </div>
      <div className="mt-4 space-y-3">
        {EARNINGS_NICHES.map((niche) => {
          const benchmark = getBenchmarkForNiche(benchmarks, niche, countryCode)
          if (!benchmark) return null

          return (
            <div
              key={niche}
              className="flex items-center justify-between rounded-lg border border-border bg-surface/50 py-3 px-4 transition-colors hover:bg-surface/70"
            >
                <span className="font-medium capitalize text-foreground">
                  {niche}
                </span>
                <div className="flex items-center gap-4">
                  <div className="text-right">
                    <div className="text-xs text-muted-foreground">Mínimo</div>
                    <div className="font-semibold text-green-600">
                      ${benchmark.cpm_min.toFixed(2)}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs text-muted-foreground">Médio</div>
                    <div className="font-semibold text-brand">
                      ${benchmark.cpm_avg.toFixed(2)}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs text-muted-foreground">Máximo</div>
                    <div className="font-semibold text-blue-600">
                      ${benchmark.cpm_max.toFixed(2)}
                    </div>
                  </div>
                  <span
                    className={`rounded-full border px-2 py-1 text-xs ${getConfidenceColor(benchmark.confidence_level)}`}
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
