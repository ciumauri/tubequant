'use client'

import {
  Search,
  TrendingDown,
  Users,
  Video,
  BarChart3,
  ArrowUpRight,
  Flame,
  Eye,
  Loader2,
  X,
  ExternalLink,
} from 'lucide-react'
import { useState, useEffect, useCallback } from 'react'
import { cn } from '@/lib/utils'
import { Sparkline } from './sparkline'
import { Dialog, DialogHeader, DialogContent } from '@/components/ui/dialog'
import { listChannels, type Channel } from '@/lib/api/channels'
import { toast } from '@/lib/utils/toast'
import { getNichesExplore, type NicheItem } from '@/lib/api/niches'
import { translateNicheName } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage'

const TREND_COLOR_MAP: Record<string, string> = {
  success: 'var(--success)',
  warning: 'var(--warning)',
  destructive: 'var(--destructive)',
  info: 'var(--info)',
}

const saturationLabels: Record<string, { labelKey: 'saturationLow' | 'saturationMedium' | 'saturationHigh'; className: string }> = {
  low: { labelKey: 'saturationLow', className: 'text-success bg-success/10' },
  medium: { labelKey: 'saturationMedium', className: 'text-warning bg-warning/10' },
  high: { labelKey: 'saturationHigh', className: 'text-destructive bg-destructive/10' },
}

export function ExplorarNichos() {
  useLocale()
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<'growth' | 'vph' | 'saturation'>('growth')
  const [data, setData] = useState<{ niches: NicheItem[]; total_hot: number; total_monitored: number; max_growth: number } | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [detailNiche, setDetailNiche] = useState<NicheItem | null>(null)
  const [detailChannels, setDetailChannels] = useState<Channel[] | null>(null)

  const fetchNiches = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getNichesExplore()
      setData(res)
    } catch (e) {
      const msg = e instanceof Error ? e.message : t('pages.explorarNichos.loadError', 'Erro ao carregar nichos')
      setError(msg)
      toast.error(t('pages.explorarNichos.loadError', 'Erro ao carregar nichos'), { description: msg })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchNiches()
  }, [fetchNiches])

  // Restaurar última pesquisa
  useEffect(() => {
    const saved = getLastSearch<{ searchQuery?: string; sortBy?: 'growth' | 'vph' | 'saturation' }>('explorar_nichos')
    if (saved?.searchQuery) setSearchQuery(saved.searchQuery)
    if (saved?.sortBy) setSortBy(saved.sortBy)
  }, [])

  // Persistir pesquisa ao mudar (debounce)
  useEffect(() => {
    const t = setTimeout(() => {
      setLastSearch('explorar_nichos', { searchQuery, sortBy })
    }, 400)
    return () => clearTimeout(t)
  }, [searchQuery, sortBy])

  const openDetail = async (niche: NicheItem) => {
    setDetailNiche(niche)
    setDetailChannels(null)
    if (niche.total_channels > 0) {
      try {
        const chs = await listChannels()
        setDetailChannels(chs.filter((c) => (c.category ?? '').trim() === niche.name))
      } catch {
        setDetailChannels([])
      }
    } else {
      setDetailChannels([])
    }
  }

  const niches = data?.niches ?? []
  const filteredNiches = niches
    .filter(
      (n) =>
        n.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        n.category.toLowerCase().includes(searchQuery.toLowerCase())
    )
    .sort((a, b) => {
      if (sortBy === 'growth') return b.growth - a.growth
      if (sortBy === 'vph') return b.avg_vph - a.avg_vph
      const satOrder = { low: 0, medium: 1, high: 2 }
      return satOrder[a.saturation] - satOrder[b.saturation]
    })

  return (
    <div data-slot="explorar-nichos-page" className="flex flex-col gap-6">
      {/* Modal Detalhes do Nicho */}
      <Dialog
        open={!!detailNiche}
        onOpenChange={(open) => !open && setDetailNiche(null)}
        title={detailNiche ? translateNicheName(detailNiche.name) : ''}
        description={detailNiche ? `${detailNiche.total_channels} canal(is) · VPH médio ${detailNiche.avg_vph.toLocaleString('pt-BR')}` : ''}
        className="max-w-lg"
      >
        <DialogContent>
          <div className="max-h-64 overflow-y-auto rounded-lg border border-border">
            {detailChannels === null ? (
              <div className="flex items-center justify-center gap-2 py-8">
                <Loader2 className="size-5 animate-spin text-brand" />
                <span className="text-sm text-foreground-subtle">{t('pages.explorarNichos.loadingChannels', 'Carregando canais...')}</span>
              </div>
            ) : detailChannels.length === 0 ? (
              <div className="py-8 text-center text-sm text-foreground-subtle">
                {detailNiche?.total_channels === 0
                  ? t('pages.explorarNichos.addChannelsHint', 'Adicione canais com este nicho no Rastreador para vê-los aqui.')
                  : t('pages.explorarNichos.noChannelFound', 'Nenhum canal encontrado.')}
              </div>
            ) : (
              <ul className="divide-y divide-border">
                {detailChannels.map((ch) => (
                  <li key={ch.id} className="flex items-center justify-between gap-3 px-4 py-3">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-foreground">{ch.title || ch.id}</p>
                      <p className="truncate text-xs text-foreground-subtle">{ch.custom_url || ch.id}</p>
                    </div>
                    <a
                      href={`https://www.youtube.com/channel/${ch.id}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="shrink-0 rounded-lg p-2 text-foreground-subtle hover:bg-accent hover:text-foreground"
                      aria-label="Abrir no YouTube"
                    >
                      <ExternalLink className="size-4" />
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </DialogContent>
      </Dialog>
      <div data-slot="niche-stats" className="grid gap-4 sm:grid-cols-3">
        <div
          data-slot="niche-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
            <Flame className="size-5 text-success" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">{t('pages.explorarNichos.trendingNiches', 'Nichos em Alta')}</p>
            <p className="text-2xl font-bold text-foreground">{loading ? '—' : (data?.total_hot ?? 0)}</p>
          </div>
        </div>
        <div
          data-slot="niche-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-info/10">
            <BarChart3 className="size-5 text-info" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">{t('pages.explorarNichos.monitoredNiches', 'Nichos Monitorados')}</p>
            <p className="text-2xl font-bold text-foreground">{loading ? '—' : (data?.total_monitored ?? 0)}</p>
          </div>
        </div>
        <div
          data-slot="niche-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-warning/10">
            <ArrowUpRight className="size-5 text-warning" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">{t('pages.explorarNichos.highestGrowth', 'Maior Crescimento')}</p>
            <p className="text-2xl font-bold text-foreground">
              {loading ? '—' : data?.max_growth != null ? `${data.max_growth >= 0 ? '+' : ''}${data.max_growth.toFixed(1)}%` : '—'}
            </p>
          </div>
        </div>
      </div>

      <div data-slot="niche-controls" className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative max-w-sm flex-1">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-foreground-subtle" />
          <input
            type="text"
            placeholder={t('pages.explorarNichos.searchPlaceholder', 'Buscar nichos...')}
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface-raised py-2.5 pl-10 pr-4 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-foreground-subtle">{t('pages.explorarNichos.sortLabel', 'Ordenar:')}</span>
          {(['growth', 'vph', 'saturation'] as const).map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setSortBy(option)}
              className={cn(
                'rounded-lg px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                sortBy === option
                  ? 'bg-primary text-primary-foreground'
                  : 'bg-surface-raised text-foreground-subtle hover:text-foreground'
              )}
            >
              {option === 'growth' ? t('pages.explorarNichos.growth', 'Crescimento') : option === 'vph' ? t('pages.explorarNichos.vph', 'VPH') : t('pages.explorarNichos.saturation', 'Saturação')}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-destructive/30 bg-destructive/10 px-5 py-3 text-sm text-destructive">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex flex-col items-center justify-center gap-3 py-16">
          <Loader2 className="size-8 animate-spin text-brand" />
          <p className="text-sm text-foreground-subtle">{t('pages.explorarNichos.loadingNiches', 'Carregando nichos...')}</p>
        </div>
      ) : (
      <div data-slot="niche-grid" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {filteredNiches.map((niche) => (
          <div
            key={niche.id}
            data-slot="niche-card"
            className="group relative overflow-hidden rounded-xl border border-border bg-surface-raised p-5 transition-colors hover:border-primary/20"
          >
            {niche.hot && niche.total_channels > 0 && (
              <div className="absolute right-4 top-4">
                <span className="inline-flex items-center gap-1 rounded-full bg-primary-glow px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-success">
                  <Flame className="size-3" />
                  Hot
                </span>
              </div>
            )}

            <div className="flex items-start gap-3">
              <div className="flex flex-col gap-1">
                <h3 className="text-sm font-semibold text-foreground">{translateNicheName(niche.name)}</h3>
                <span className="text-[11px] text-foreground-subtle">{translateNicheName(niche.category ?? '')}</span>
              </div>
            </div>

            <div className="mt-4 flex items-end justify-between">
              <div className="flex flex-col gap-0.5">
                <span className="text-[11px] font-medium uppercase tracking-wider text-foreground-subtle">{t('pages.explorarNichos.avgVphLabel', 'VPH Médio')}</span>
                <span className="text-xl font-bold tabular-nums text-foreground">
                  {niche.avg_vph.toLocaleString('pt-BR')}
                </span>
              </div>
              <Sparkline
                data={niche.trend}
                width={72}
                height={32}
                color={TREND_COLOR_MAP[niche.trend_color_var] ?? 'var(--success)'}
              />
            </div>

            <div className="mt-4 grid grid-cols-3 gap-3 border-t border-border pt-4">
              <div className="flex flex-col gap-0.5">
                <span className="text-[10px] uppercase tracking-wider text-foreground-subtle">Canais</span>
                <span className="flex items-center gap-1 text-xs font-semibold text-foreground">
                  <Users className="size-3 text-foreground-subtle" />
                  {niche.total_channels}
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="text-[10px] uppercase tracking-wider text-foreground-subtle">{t('pages.explorarNichos.videosLabel', 'Vídeos')}</span>
                <span className="flex items-center gap-1 text-xs font-semibold text-foreground">
                  <Video className="size-3 text-foreground-subtle" />
                  {niche.total_videos}
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="text-[10px] uppercase tracking-wider text-foreground-subtle">{t('pages.explorarNichos.saturationLabel', 'Saturação')}</span>
                <span
                  className={cn(
                    'inline-flex w-fit items-center rounded px-1.5 py-0.5 text-[10px] font-bold',
                    saturationLabels[niche.saturation].className
                  )}
                >
                  {t(`pages.explorarNichos.${saturationLabels[niche.saturation].labelKey}`, saturationLabels[niche.saturation].labelKey === 'saturationLow' ? 'Baixa' : saturationLabels[niche.saturation].labelKey === 'saturationMedium' ? 'Média' : 'Alta')}
                </span>
              </div>
            </div>

            <div className="mt-4 flex items-center justify-between">
              <div className="flex items-center gap-1">
                {niche.growth >= 0 ? (
                  <ArrowUpRight className="size-3.5 text-success" />
                ) : (
                  <TrendingDown className="size-3.5 text-destructive" />
                )}
                <span
                  className={cn(
                    'text-xs font-semibold',
                    niche.growth >= 0 ? 'text-success' : 'text-destructive'
                  )}
                >
                  {niche.growth >= 0 ? '+' : ''}
                  {niche.growth}%
                </span>
                <span className="text-[11px] text-foreground-subtle">crescimento</span>
              </div>
              <button
                type="button"
                aria-label={`Ver detalhes de ${translateNicheName(niche.name)}`}
                onClick={() => openDetail(niche)}
                className="flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-foreground-subtle transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Eye className="size-3.5" />
                {t('pages.explorarNichos.details', 'Detalhes')}
              </button>
            </div>
          </div>
        ))}
      </div>
      )}

      {!loading && !error && filteredNiches.length === 0 && (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-border bg-surface-raised py-12">
          <Search className="size-8 text-foreground-subtle" />
          <p className="text-sm text-foreground-subtle text-center">
            {t('pages.explorarNichos.noNicheForSearch', 'Nenhum nicho encontrado com essa busca.')}
          </p>
        </div>
      )}
    </div>
  )
}
