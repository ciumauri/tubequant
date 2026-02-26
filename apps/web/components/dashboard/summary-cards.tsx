'use client'

import { useState, useEffect } from 'react'
import type { ElementType } from 'react'
import { Video, TrendingUp, Flame, Loader2 } from 'lucide-react'
import { cn } from '@/lib/utils'
import { getDashboardSummary, type DashboardSummary as SummaryType } from '@/lib/api/dashboard'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

interface SummaryCardProps {
  title: string
  value: string
  icon: ElementType
  accentColor: string
  accentBg: string
}

function SummaryCard({ title, value, icon: Icon, accentColor, accentBg }: SummaryCardProps) {
  return (
    <div
      data-slot="summary-card"
      className="group relative overflow-hidden rounded-xl border border-border bg-surface-raised p-5 transition-colors hover:border-brand/20"
    >
      <div className="flex items-start justify-between">
        <div data-slot="summary-card-content" className="flex flex-col gap-1">
          <span className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">
            {title}
          </span>
          <span className="text-3xl font-bold tracking-tight text-foreground">
            {value}
          </span>
        </div>
        <div
          data-slot="summary-card-icon"
          className={cn('flex h-10 w-10 items-center justify-center rounded-lg', accentBg)}
        >
          <Icon className={cn('size-5', accentColor)} />
        </div>
      </div>
    </div>
  )
}

function formatNumber(n: number | null): string {
  if (n == null) return '—'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toLocaleString('pt-BR')
}

interface SummaryCardsProps {
  refreshTrigger?: number
}

export function SummaryCards({ refreshTrigger = 0 }: SummaryCardsProps) {
  useLocale()
  const [summary, setSummary] = useState<SummaryType | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getDashboardSummary()
      .then(setSummary)
      .catch((e) => setError(e instanceof Error ? e.message : t('dashboard.summaryLoadError', 'Erro ao carregar')))
      .finally(() => setLoading(false))
  }, [refreshTrigger])

  if (loading) {
    return (
      <div data-slot="summary-cards" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[1, 2, 3].map((i) => (
          <div
            key={i}
            data-slot="summary-card"
            className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
          >
            <Loader2 className="size-6 animate-spin text-foreground-subtle" />
            <span className="text-sm text-foreground-subtle">{t('dashboard.summaryLoading', 'Carregando...')}</span>
          </div>
        ))}
      </div>
    )
  }

  if (error) {
    return (
      <div data-slot="summary-cards" className="rounded-xl border border-border bg-surface-raised p-5">
        <p className="text-sm text-foreground-subtle">{error}</p>
      </div>
    )
  }

  const s = summary!
  const cards: SummaryCardProps[] = [
    {
      title: t('dashboard.summaryVideosMonitored', 'Vídeos Monitorados'),
      value: formatNumber(s.total_videos),
      icon: Video,
      accentColor: 'text-info',
      accentBg: 'bg-info/10',
    },
    {
      title: t('dashboard.summaryAvgVph', 'Média VPH da Rede'),
      value: s.avg_vph != null ? formatNumber(Math.round(s.avg_vph)) : '—',
      icon: TrendingUp,
      accentColor: 'text-success',
      accentBg: 'bg-primary-glow',
    },
    {
      title: t('dashboard.summaryOutliersDetected', 'Outliers Detectados'),
      value: formatNumber(s.total_outliers),
      icon: Flame,
      accentColor: 'text-warning',
      accentBg: 'bg-warning/10',
    },
  ]

  return (
    <div data-slot="summary-cards" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {cards.map((card) => (
        <SummaryCard key={card.title} {...card} />
      ))}
    </div>
  )
}
