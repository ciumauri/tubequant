'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { DollarSign } from 'lucide-react'
import type { EarningsEstimate } from './types'
import {
  getConfidenceColor,
  getConfidenceText,
  formatEarningsCurrency,
  formatEarningsNumber,
} from './types'

interface EarningsEstimatorResultsProps {
  estimate: EarningsEstimate
}

export function EarningsEstimatorResults({ estimate }: EarningsEstimatorResultsProps) {
  const periodLabel = estimate.period === 'monthly' ? 'Mensais' : 'Anuais'
  const viewsLabel = estimate.period === 'monthly' ? 'por Mês' : 'por Ano'

  return (
    <Card className="border-border" data-slot="earnings-estimator-results">
      <CardHeader>
        <CardTitle className="text-foreground">Resultados da Estimativa</CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-lg border border-border bg-surface p-4 text-center">
            <div className="text-2xl font-bold text-brand">
              {formatEarningsCurrency(estimate.earnings.avg_usd)}
            </div>
            <div className="text-sm text-muted-foreground">
              Ganhos {periodLabel} (Média)
            </div>
          </div>

          <div className="rounded-lg border border-border bg-surface p-4 text-center">
            <div className="text-lg font-semibold text-foreground">
              {formatEarningsNumber(estimate.estimated_views)}
            </div>
            <div className="text-sm text-muted-foreground">
              Views Estimadas {viewsLabel}
            </div>
          </div>

          <div className="rounded-lg border border-border bg-surface p-4 text-center">
            <div
              className={`rounded-full border px-3 py-1 text-lg font-semibold ${getConfidenceColor(estimate.confidence)}`}
            >
              {getConfidenceText(estimate.confidence)}
            </div>
            <div className="mt-1 text-sm text-muted-foreground">
              Confiança da Estimativa
            </div>
          </div>
        </div>

        <div className="space-y-4">
          <h3 className="flex items-center gap-2 text-lg font-semibold text-foreground">
            <DollarSign className="size-4 text-foreground" />
            <span className="text-foreground">Detalhes dos Ganhos</span>
          </h3>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface p-3">
                <span className="text-muted-foreground">Mínimo:</span>
                <span className="font-semibold text-green-600">
                  {formatEarningsCurrency(estimate.earnings.min_usd)}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface p-3">
                <span className="text-muted-foreground">Médio:</span>
                <span className="font-semibold text-brand">
                  {formatEarningsCurrency(estimate.earnings.avg_usd)}
                </span>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface p-3">
                <span className="text-muted-foreground">Máximo:</span>
                <span className="font-semibold text-blue-600">
                  {formatEarningsCurrency(estimate.earnings.max_usd)}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface p-3">
                <span className="text-muted-foreground">Moeda:</span>
                <span className="font-semibold text-foreground">{estimate.currency}</span>
              </div>
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <h3 className="text-lg font-semibold text-foreground">CPM Utilizado</h3>
          <div className="grid gap-2 md:grid-cols-3">
            <div className="rounded-lg border border-border bg-surface p-3 text-center">
              <div className="text-sm text-muted-foreground">Mínimo</div>
              <div className="font-semibold text-green-600">
                ${estimate.cpm.min.toFixed(2)}
              </div>
            </div>
            <div className="rounded-lg border border-border bg-surface p-3 text-center">
              <div className="text-sm text-muted-foreground">Médio</div>
              <div className="font-semibold text-brand">
                ${estimate.cpm.avg.toFixed(2)}
              </div>
            </div>
            <div className="rounded-lg border border-border bg-surface p-3 text-center">
              <div className="text-sm text-muted-foreground">Máximo</div>
              <div className="font-semibold text-blue-600">
                ${estimate.cpm.max.toFixed(2)}
              </div>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
