'use client'

import { DollarSign, Eye, Award, Shield } from 'lucide-react'
import { cn } from '@/lib/utils'
import { t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'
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
  useLocale()
  const periodLabel = estimate.period === 'monthly' ? t('pages.earnings.monthly', 'Mensais') : t('pages.earnings.annual', 'Anuais')
  const viewsLabel = estimate.period === 'monthly' ? t('pages.earnings.perMonth', 'por Mês') : t('pages.earnings.perYear', 'por Ano')

  return (
    <div
      className="rounded-2xl border border-border bg-surface-raised p-4 shadow-sm transition-all duration-200 sm:p-5 sm:shadow-md md:p-6 hover:border-brand/15 hover:shadow-lg"
      data-slot="earnings-estimator-results"
    >
      <div className="flex items-center gap-2.5">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
          <Award className="size-4 text-brand" />
        </div>
        <h3 className="text-base font-semibold tracking-tight text-foreground sm:text-lg">
          {t('pages.earnings.resultsTitle', 'Resultados da Estimativa')}
        </h3>
      </div>

      <div className="mt-5 space-y-5 sm:mt-6 sm:space-y-6">
        {/* Cards de métricas: 1 col no mobile, 3 a partir de sm */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 sm:gap-4">
          <div className="group rounded-xl border border-border bg-surface/50 p-4 transition-colors hover:border-brand/15 hover:bg-surface/80 sm:p-4">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow text-primary">
                <DollarSign className="size-5" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  {t('pages.earnings.earningsLabel', 'Ganhos')} {periodLabel} ({t('pages.earnings.average', 'Média')})
                </p>
                <p className="mt-0.5 text-xl font-bold tabular-nums text-foreground sm:text-2xl group-hover:text-brand/90">
                  {formatEarningsCurrency(estimate.earnings.avg_usd)}
                </p>
              </div>
            </div>
          </div>

          <div className="group rounded-xl border border-border bg-surface/50 p-4 transition-colors hover:border-brand/15 hover:bg-surface/80 sm:p-4">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-info/10 text-info">
                <Eye className="size-5" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  {t('pages.earnings.viewsEstimatedLabel', 'Views estimadas')} {viewsLabel}
                </p>
                <p className="mt-0.5 text-xl font-bold tabular-nums text-foreground sm:text-2xl group-hover:text-brand/90">
                  {formatEarningsNumber(estimate.estimated_views)}
                </p>
              </div>
            </div>
          </div>

          <div className="group rounded-xl border border-border bg-surface/50 p-4 transition-colors hover:border-brand/15 hover:bg-surface/80 sm:p-4">
            <div className="flex items-center gap-3">
              <div
                className={cn(
                  'flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border',
                  getConfidenceColor(estimate.confidence)
                )}
              >
                <Shield className="size-5" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  {t('pages.earnings.confidence', 'Confiança')}
                </p>
                <p className="mt-0.5 text-lg font-bold text-foreground sm:text-xl">
                  {getConfidenceText(estimate.confidence)}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Detalhes dos ganhos: 1 col no mobile, 2 a partir de sm */}
        <section className="space-y-3">
          <h4 className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <DollarSign className="size-4 text-brand/80" />
            {t('pages.earnings.earningsDetails', 'Detalhes dos Ganhos')}
          </h4>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 sm:gap-3">
            <div className="flex items-center justify-between rounded-lg border border-border bg-surface/40 px-3 py-2.5 sm:px-4 sm:py-3">
              <span className="text-sm text-muted-foreground">{t('pages.earnings.min', 'Mínimo')}</span>
              <span className="font-semibold tabular-nums text-emerald-600 dark:text-emerald-400">
                {formatEarningsCurrency(estimate.earnings.min_usd)}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-border bg-surface/40 px-3 py-2.5 sm:px-4 sm:py-3">
              <span className="text-sm text-muted-foreground">{t('pages.earnings.avg', 'Médio')}</span>
              <span className="font-semibold tabular-nums text-brand">
                {formatEarningsCurrency(estimate.earnings.avg_usd)}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-border bg-surface/40 px-3 py-2.5 sm:px-4 sm:py-3">
              <span className="text-sm text-muted-foreground">{t('pages.earnings.max', 'Máximo')}</span>
              <span className="font-semibold tabular-nums text-blue-600 dark:text-blue-400">
                {formatEarningsCurrency(estimate.earnings.max_usd)}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-border bg-surface/40 px-3 py-2.5 sm:px-4 sm:py-3">
              <span className="text-sm text-muted-foreground">{t('pages.earnings.currency', 'Moeda')}</span>
              <span className="font-medium text-foreground">{estimate.currency}</span>
            </div>
          </div>
        </section>

        {/* CPM: 1 col no mobile, 3 a partir de sm */}
        <section className="space-y-2">
          <h4 className="text-sm font-semibold text-foreground">{t('pages.earnings.cpmUsed', 'CPM Utilizado')}</h4>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3 sm:gap-3">
            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-3 py-2.5 text-center sm:py-3">
              <div className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground sm:text-xs">
                {t('pages.earnings.min', 'Mínimo')}
              </div>
              <div className="mt-1 font-bold tabular-nums text-emerald-600 dark:text-emerald-400">
                ${estimate.cpm.min.toFixed(2)}
              </div>
            </div>
            <div className="rounded-xl border border-brand/20 bg-primary-glow px-3 py-2.5 text-center sm:py-3">
              <div className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground sm:text-xs">
                {t('pages.earnings.avg', 'Médio')}
              </div>
              <div className="mt-1 font-bold tabular-nums text-brand">
                ${estimate.cpm.avg.toFixed(2)}
              </div>
            </div>
            <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 px-3 py-2.5 text-center sm:py-3">
              <div className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground sm:text-xs">
                {t('pages.earnings.max', 'Máximo')}
              </div>
              <div className="mt-1 font-bold tabular-nums text-blue-600 dark:text-blue-400">
                ${estimate.cpm.max.toFixed(2)}
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
