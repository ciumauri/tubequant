'use client'

import { DollarSign, Eye, Award, Shield } from 'lucide-react'
import { cn } from '@/lib/utils'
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
    <div
      className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20"
      data-slot="earnings-estimator-results"
    >
      <div className="flex items-center gap-2">
        <Award className="size-5 text-brand" />
        <h3 className="font-semibold text-foreground">Resultados da Estimativa</h3>
      </div>
      <div className="mt-4 space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="group rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow text-primary">
                <DollarSign className="size-5" />
              </div>
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">
                  Ganhos {periodLabel} (Média)
                </p>
                <p className="text-2xl font-bold text-foreground transition-colors group-hover:text-brand">
                  {formatEarningsCurrency(estimate.earnings.avg_usd)}
                </p>
              </div>
            </div>
          </div>

          <div className="group rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-info/10 text-info">
                <Eye className="size-5" />
              </div>
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">
                  Views estimadas {viewsLabel}
                </p>
                <p className="text-2xl font-bold text-foreground transition-colors group-hover:text-brand">
                  {formatEarningsNumber(estimate.estimated_views)}
                </p>
              </div>
            </div>
          </div>

          <div className="group rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
            <div className="flex items-center gap-3">
              <div className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border', getConfidenceColor(estimate.confidence))}>
                <Shield className="size-5" />
              </div>
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">
                  Confiança
                </p>
                <p className="text-lg font-bold text-foreground">
                  {getConfidenceText(estimate.confidence)}
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="space-y-4">
          <h3 className="flex items-center gap-2 font-semibold text-foreground">
            <DollarSign className="size-5 text-brand" />
            Detalhes dos Ganhos
          </h3>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface/50 p-3">
                <span className="text-muted-foreground">Mínimo:</span>
                <span className="font-semibold text-green-600">
                  {formatEarningsCurrency(estimate.earnings.min_usd)}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface/50 p-3">
                <span className="text-muted-foreground">Médio:</span>
                <span className="font-semibold text-brand">
                  {formatEarningsCurrency(estimate.earnings.avg_usd)}
                </span>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface/50 p-3">
                <span className="text-muted-foreground">Máximo:</span>
                <span className="font-semibold text-blue-600">
                  {formatEarningsCurrency(estimate.earnings.max_usd)}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface/50 p-3">
                <span className="text-muted-foreground">Moeda:</span>
                <span className="font-semibold text-foreground">{estimate.currency}</span>
              </div>
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-foreground">CPM Utilizado</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-lg border border-success/20 bg-success/5 p-3 text-center">
              <div className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Mínimo</div>
              <div className="mt-1 font-bold text-success">${estimate.cpm.min.toFixed(2)}</div>
            </div>
            <div className="rounded-lg border border-brand/20 bg-primary-glow p-3 text-center">
              <div className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Médio</div>
              <div className="mt-1 font-bold text-brand">${estimate.cpm.avg.toFixed(2)}</div>
            </div>
            <div className="rounded-lg border border-info/20 bg-info/5 p-3 text-center">
              <div className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Máximo</div>
              <div className="mt-1 font-bold text-info">${estimate.cpm.max.toFixed(2)}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
