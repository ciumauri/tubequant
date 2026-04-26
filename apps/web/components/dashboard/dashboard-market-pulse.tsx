'use client'

import { useEffect, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { Link } from '@/components/link'
import { getTrendingSeeds } from '@/lib/api/dashboard'
import {
  getChannelRanking,
  getGrowthRanking,
  type ChannelRanking,
  type GrowthRankingsItem,
} from '@/lib/api/ranking'
import { ChartSkeleton, CardSkeleton, Skeleton } from '@/components/dashboard/skeletons'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'
import { TrendingUp, BarChart2 } from 'lucide-react'

const BAR_COLORS = ['#22c55e', '#3b82f6', '#f59e0b', '#8b5cf6', '#ec4899', '#14b8a6', '#f97316', '#06b6d4']

function truncateLabel(s: string, max = 20) {
  const t = s.trim()
  return t.length > max ? `${t.slice(0, max - 1)}…` : t
}

function seedRows(seeds: string[], max: number) {
  return seeds.slice(0, max).map((full, i) => ({
    name: truncateLabel(full, 22),
    full,
    value: max - i,
  }))
}

function formatCompact(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toLocaleString('pt-BR')
}

function formatGrowth(growth: number) {
  const f = growth.toFixed(1)
  return growth >= 0 ? `+${f}%` : `${f}%`
}

type TooltipSeedProps = {
  active?: boolean
  payload?: Array<{ payload: { full: string; name: string } }>
  label?: string
}

function SeedBarTooltip({ active, payload }: TooltipSeedProps) {
  if (!active || !payload?.[0]) return null
  const p = payload[0].payload
  return (
    <div
      className="rounded-lg border border-border bg-surface px-3 py-2 text-xs shadow-md"
      style={{ maxWidth: 280 }}
    >
      <p className="font-medium text-foreground wrap-break-word">{p.full || p.name}</p>
      <p className="text-foreground-subtle mt-0.5">{t('dashboard.marketPulse.seedHint', 'Termo (autocomplete YouTube)')}</p>
    </div>
  )
}

function TrendingBarBlock({
  title,
  data,
  empty,
}: {
  title: string
  data: ReturnType<typeof seedRows>
  empty: string
}) {
  if (data.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-surface p-4">
        <h3 className="text-sm font-semibold text-foreground mb-2">{title}</h3>
        <p className="text-sm text-muted-foreground">{empty}</p>
      </div>
    )
  }

  return (
    <div className="bg-surface border border-border rounded-xl p-4">
      <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
        <BarChart2 className="size-4 text-primary" />
        {title}
      </h3>
      <div className="h-[min(20rem,60vh)]">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart layout="vertical" data={data} margin={{ top: 4, right: 12, left: 0, bottom: 4 }} barSize={18}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
            <XAxis type="number" hide domain={[0, 'dataMax + 1']} />
            <YAxis
              type="category"
              dataKey="name"
              width={100}
              tick={{ fill: 'var(--foreground-subtle)', fontSize: 10 }}
              interval={0}
            />
            <Tooltip content={<SeedBarTooltip />} cursor={{ fill: 'var(--muted)', opacity: 0.2 }} />
            <Bar dataKey="value" radius={[0, 4, 4, 0]}>
              {data.map((_, i) => (
                <Cell key={i} fill={BAR_COLORS[i % BAR_COLORS.length]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

function PlatformChannelsBlock({ channels, empty }: { channels: ChannelRanking[]; empty: string }) {
  if (channels.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-border bg-surface-raised p-4">
        <h3 className="text-sm font-semibold text-foreground mb-1 flex items-center gap-2">
          <TrendingUp className="size-4 text-amber-500" />
          {t('dashboard.marketPulse.platformTitle', 'Canais em destaque')}
        </h3>
        <p className="text-sm text-muted-foreground mb-2">{empty}</p>
        <Link href="/dashboard/ranking" className="text-sm font-medium text-primary hover:underline">
          {t('dashboard.marketPulse.openRanking', 'Abrir ranking de canais')}
        </Link>
      </div>
    )
  }

  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="mb-3 flex items-start justify-between gap-2">
        <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
          <TrendingUp className="size-4 text-amber-500" />
          {t('dashboard.marketPulse.platformTitle', 'Canais em destaque')}
        </h3>
        <Link href="/dashboard/ranking" className="shrink-0 text-xs font-medium text-primary hover:underline">
          {t('common.viewAll', 'Ver tudo')}
        </Link>
      </div>
      <ul className="space-y-2">
        {channels.map((ch) => (
          <li key={ch.channel_id} className="flex items-center gap-2 min-w-0 text-sm">
            {ch.thumbnail_url ? (
              <img
                src={ch.thumbnail_url}
                alt=""
                className="size-8 shrink-0 rounded-full object-cover border border-border"
                loading="lazy"
              />
            ) : (
              <div className="size-8 shrink-0 rounded-full bg-muted" />
            )}
            <div className="min-w-0 flex-1">
              <Link
                href={`/dashboard/channel/${ch.channel_id}`}
                className="font-medium text-foreground truncate block hover:text-primary"
              >
                {ch.title}
              </Link>
            </div>
            <span className="shrink-0 text-xs text-muted-foreground font-mono tabular-nums">{formatGrowth(ch.growth_7d)}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function TrackedGrowthBlock({ items, empty }: { items: GrowthRankingsItem[]; empty: string }) {
  if (items.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-border bg-surface-raised p-4">
        <h3 className="text-sm font-semibold text-foreground mb-1">
          {t('dashboard.marketPulse.trackedTitle', 'Crescimento nos seus canais (7d)')}
        </h3>
        <p className="text-sm text-muted-foreground mb-2">{empty}</p>
        <Link href="/dashboard/channel-discovery" className="text-sm font-medium text-primary hover:underline">
          {t('dashboard.marketPulse.openTracker', 'Ir ao rastreador de canais')}
        </Link>
      </div>
    )
  }

  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="mb-3 flex items-start justify-between gap-2">
        <h3 className="text-sm font-semibold text-foreground">
          {t('dashboard.marketPulse.trackedTitle', 'Crescimento nos seus canais (7d)')}
        </h3>
        <Link href="/dashboard/channel-discovery" className="shrink-0 text-xs font-medium text-primary hover:underline">
          {t('common.viewAll', 'Ver tudo')}
        </Link>
      </div>
      <ul className="space-y-2">
        {items.map((ch) => (
          <li key={ch.channel_id} className="flex items-center gap-2 min-w-0 text-sm">
            {ch.thumbnail_url ? (
              <img
                src={ch.thumbnail_url}
                alt=""
                className="size-8 shrink-0 rounded-full object-cover border border-border"
                loading="lazy"
              />
            ) : (
              <div className="size-8 shrink-0 rounded-full bg-muted" />
            )}
            <div className="min-w-0 flex-1">
              <Link
                href={`/dashboard/channel/${ch.channel_id}`}
                className="font-medium text-foreground truncate block hover:text-primary"
              >
                {ch.title || t('dashboard.marketPulse.untitledChannel', 'Canal sem título')}
              </Link>
              <span className="text-xs text-muted-foreground">
                {t('dashboard.marketPulse.views7d', 'Views 7d')}: {formatCompact(ch.views_gained_7d)} ·{' '}
                {t('dashboard.marketPulse.subs7d', 'Subs 7d')}: {formatCompact(ch.subscribers_gained_7d)}
              </span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}

export interface DashboardMarketPulseProps {
  /** Increment to refetch (ex.: após "Atualizar dados"). */
  refreshTrigger?: number
}

export function DashboardMarketPulse({ refreshTrigger = 0 }: DashboardMarketPulseProps) {
  useLocale()
  const [loading, setLoading] = useState(true)
  const [seeds, setSeeds] = useState<{ brasil: string[]; global: string[] }>({ brasil: [], global: [] })
  const [seedsError, setSeedsError] = useState<string | null>(null)
  const [platform, setPlatform] = useState<ChannelRanking[]>([])
  const [tracked, setTracked] = useState<GrowthRankingsItem[]>([])

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setSeedsError(null)

      let br: string[] = []
      let gl: string[] = []
      let trendErr: string | null = null
      try {
        const s = await getTrendingSeeds()
        br = s.brasil || []
        gl = s.global || []
      } catch (e) {
        trendErr = e instanceof Error ? e.message : String(e)
      }

      const [rankRes, growth] = await Promise.all([
        getChannelRanking({ sort_by: 'growth', order: 'desc', limit: 8 }).catch(() => null),
        getGrowthRanking(6).catch(() => null),
      ])
      if (cancelled) return
      setSeeds({ brasil: br, global: gl })
      setSeedsError(trendErr)
      setPlatform(rankRes?.channels ?? [])
      setTracked(growth ?? [])
      setLoading(false)
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [refreshTrigger])

  const brData = seedRows(seeds.brasil, 8)
  const glData = seedRows(seeds.global, 8)

  if (loading) {
    return (
      <section data-slot="dashboard-market-pulse" className="space-y-4" aria-busy>
        <div className="space-y-1">
          <Skeleton className="h-6 w-64" />
          <Skeleton className="h-4 w-full max-w-xl" />
          <div className="flex flex-wrap gap-3 pt-1">
            <Skeleton className="h-4 w-36" />
            <Skeleton className="h-4 w-32" />
          </div>
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <ChartSkeleton />
          <ChartSkeleton />
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <CardSkeleton rows={4} />
          <CardSkeleton rows={3} />
        </div>
      </section>
    )
  }

  return (
    <section data-slot="dashboard-market-pulse" className="space-y-4">
      <div className="space-y-1">
        <h2 className="text-lg font-semibold text-foreground">
          {t('dashboard.marketPulse.heading', 'Pulso do YouTube e mercado')}
        </h2>
        <p className="text-sm text-muted-foreground max-w-2xl">
          {t(
            'dashboard.marketPulse.subheading',
            'Tendências reais (autocomplete), canais a bombar no ranking global e, abaixo, o que é seu no rastreador.'
          )}
        </p>
        <p className="text-xs text-muted-foreground">
          {t('dashboard.marketPulse.hint', 'A secção seguinte mostra apenas os seus canais e outliers rastreados.')}
        </p>
        <div className="flex flex-wrap gap-3 text-sm">
          <Link href="/dashboard/keyword-analyzer" className="font-medium text-primary hover:underline">
            {t('dashboard.marketPulse.linkAnalyzer', 'Keyword analyzer')}
          </Link>
          <span className="text-border" aria-hidden>
            ·
          </span>
          <Link href="/dashboard/ranking" className="font-medium text-primary hover:underline">
            {t('dashboard.marketPulse.linkRanking', 'Ranking de canais')}
          </Link>
        </div>
      </div>

      {seedsError && (
        <div
          className={cn('rounded-lg border border-destructive/40 bg-destructive/5 px-3 py-2 text-sm text-foreground')}
          role="status"
        >
          {t('dashboard.marketPulse.seedsError', 'Não foi possível carregar as tendências.')}{' '}
          <span className="text-muted-foreground">({seedsError})</span>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <TrendingBarBlock
          title={t('dashboard.marketPulse.chartBr', 'Brasil — termos em alta')}
          data={brData}
          empty={t('dashboard.marketPulse.seedsEmpty', 'Nenhum termo disponível neste momento.')}
        />
        <TrendingBarBlock
          title={t('dashboard.marketPulse.chartGlobal', 'Global (US) — termos em alta')}
          data={glData}
          empty={t('dashboard.marketPulse.seedsEmpty', 'Nenhum termo disponível neste momento.')}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <PlatformChannelsBlock
          channels={platform}
          empty={t(
            'dashboard.marketPulse.platformEmpty',
            'Sem entradas no ranking por crescimento. Explore o módulo de descoberta ou tente mais tarde.'
          )}
        />
        <TrackedGrowthBlock
          items={tracked}
          empty={t('dashboard.marketPulse.trackedEmpty', 'Ainda não tem canais rastreados ou sem dados de 7d.')}
        />
      </div>
    </section>
  )
}
