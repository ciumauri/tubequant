'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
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
    <Card className="border-border" data-slot="earnings-estimator-benchmarks">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Info className="size-4 text-foreground" />
          <span className="text-sm font-medium text-foreground">
            Benchmarks de CPM - {countryName}
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          {EARNINGS_NICHES.map((niche) => {
            const benchmark = getBenchmarkForNiche(benchmarks, niche, countryCode)
            if (!benchmark) return null

            return (
              <div
                key={niche}
                className="flex items-center justify-between rounded-lg border border-border bg-surface p-3"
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
      </CardContent>
    </Card>
  )
}
