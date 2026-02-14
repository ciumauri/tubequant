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
import { listChannels, type Channel } from '@/lib/api/channels'
import { toast } from '@/lib/utils/toast'
import { API_BASE_URL } from '@/lib/api/config'
import { getStoredToken } from '@/lib/api/auth'
import { getScrapedNiches, type ScrapedNicheItem } from '@/lib/api/dashboard'

interface NicheItem {
  id: string
  name: string
  category: string
  avg_vph: number
  total_channels: number
  total_videos: string
  growth: number
  saturation: 'low' | 'medium' | 'high'
  trend: number[]
  trend_color_var: string
  hot: boolean
}

// Função para buscar nichos do backend
async function getNichesExplore() {
  const token = getStoredToken()
  const headers: HeadersInit = { 'Content-Type': 'application/json' }
  if (token) headers['Authorization'] = `Bearer ${token}`
  
  const response = await fetch(`${API_BASE_URL}/api/dashboard/scraped-videos/niches`, {
    method: 'GET',
    headers,
  })
  
  if (!response.ok) {
    throw new Error('Erro ao buscar nichos')
  }
  
  const scrapedNiches = await response.json()
  
  // Transformar dados do scraper para o formato esperado pelo frontend
  return {
    niches: scrapedNiches.map((niche: ScrapedNicheItem) => ({
      id: niche.source.toLowerCase().replace(" ", "-"),
      name: niche.source,
      category: niche.source,
      avg_vph: 0, // Scraper não tem VPH
      total_channels: 0, // Scraper não tem total de canais
      total_videos: niche.video_count.toString(),
      growth: 0, // Scraper não tem crescimento
      saturation: 'low' as const, // Scraper não tem saturação
      trend: [0, 0, 0, 0, 0, 0, 0], // Scraper não tem trend
      trend_color_var: 'info' as const,
      hot: false, // Scraper não tem hot
    })),
    total_hot: 0,
    total_monitored: scrapedNiches.length,
    max_growth: 0
  }
}

const TREND_COLOR_MAP: Record<string, string> = {
  success: 'var(--success)',
  warning: 'var(--warning)',
  destructive: 'var(--destructive)',
  info: 'var(--info)',
}

const saturationLabels: Record<string, { label: string; className: string }> = {
  low: { label: 'Baixa', className: 'text-success bg-success/10' },
  medium: { label: 'Média', className: 'text-warning bg-warning/10' },
  high: { label: 'Alta', className: 'text-destructive bg-destructive/10' },
}

export function ExplorarNichos() {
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
      const msg = e instanceof Error ? e.message : 'Erro ao carregar nichos'
      setError(msg)
      toast.error('Erro ao carregar nichos', { description: msg })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchNiches()
  }, [fetchNiches])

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
      {detailNiche && (
        <div
          data-slot="niche-detail-modal"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
          onClick={() => setDetailNiche(null)}
          role="dialog"
          aria-modal="true"
          aria-labelledby="niche-detail-title"
        >
          <div
            className="w-full max-w-lg rounded-xl border border-border bg-surface-raised p-6 shadow-lg"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h2 id="niche-detail-title" className="text-lg font-semibold text-foreground">
                {detailNiche.name}
              </h2>
              <button
                type="button"
                onClick={() => setDetailNiche(null)}
                className="rounded-lg p-2 text-foreground-subtle hover:bg-accent hover:text-foreground"
                aria-label="Fechar"
              >
                <X className="size-5" />
              </button>
            </div>
            <p className="mt-1 text-sm text-foreground-subtle">
              {detailNiche.total_channels} canal(is) · VPH médio {detailNiche.avg_vph.toLocaleString('pt-BR')}
            </p>
            <div className="mt-4 max-h-64 overflow-y-auto rounded-lg border border-border">
              {detailChannels === null ? (
                <div className="flex items-center justify-center gap-2 py-8">
                  <Loader2 className="size-5 animate-spin text-brand" />
                  <span className="text-sm text-foreground-subtle">Carregando canais...</span>
                </div>
              ) : detailChannels.length === 0 ? (
                <div className="py-8 text-center text-sm text-foreground-subtle">
                  {detailNiche.total_channels === 0
                    ? 'Adicione canais com este nicho no Rastreador para vê-los aqui.'
                    : 'Nenhum canal encontrado.'}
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
          </div>
        </div>
      )}
      <div data-slot="niche-stats" className="grid gap-4 sm:grid-cols-3">
        <div
          data-slot="niche-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
            <Flame className="size-5 text-success" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Nichos em Alta</p>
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
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Nichos Monitorados</p>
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
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Maior Crescimento</p>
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
            placeholder="Buscar nichos..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface-raised py-2.5 pl-10 pr-4 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-foreground-subtle">Ordenar:</span>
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
              {option === 'growth' ? 'Crescimento' : option === 'vph' ? 'VPH' : 'Saturação'}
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
          <p className="text-sm text-foreground-subtle">Carregando nichos...</p>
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
                <h3 className="text-sm font-semibold text-foreground">{niche.name}</h3>
                <span className="text-[11px] text-foreground-subtle">{niche.category}</span>
              </div>
            </div>

            <div className="mt-4 flex items-end justify-between">
              <div className="flex flex-col gap-0.5">
                <span className="text-[11px] font-medium uppercase tracking-wider text-foreground-subtle">VPH Médio</span>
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
                <span className="text-[10px] uppercase tracking-wider text-foreground-subtle">Vídeos</span>
                <span className="flex items-center gap-1 text-xs font-semibold text-foreground">
                  <Video className="size-3 text-foreground-subtle" />
                  {niche.total_videos}
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="text-[10px] uppercase tracking-wider text-foreground-subtle">Saturação</span>
                <span
                  className={cn(
                    'inline-flex w-fit items-center rounded px-1.5 py-0.5 text-[10px] font-bold',
                    saturationLabels[niche.saturation].className
                  )}
                >
                  {saturationLabels[niche.saturation].label}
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
                aria-label={`Ver detalhes de ${niche.name}`}
                onClick={() => openDetail(niche)}
                className="flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-foreground-subtle transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Eye className="size-3.5" />
                Detalhes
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
            Nenhum nicho encontrado com essa busca.
          </p>
        </div>
      )}
    </div>
  )
}
