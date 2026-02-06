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
} from 'lucide-react'
import { useState } from 'react'
import { cn } from '@/lib/utils'
import { Sparkline } from './sparkline'

interface NicheData {
  id: string
  name: string
  category: string
  avgVph: number
  totalChannels: number
  totalVideos: string
  growth: number
  saturation: 'low' | 'medium' | 'high'
  trend: number[]
  trendColorVar: 'success' | 'warning' | 'destructive' | 'info'
  hot: boolean
}

const mockNiches: NicheData[] = [
  { id: '1', name: 'IA Generativa', category: 'Tecnologia', avgVph: 8420, totalChannels: 342, totalVideos: '12.4K', growth: 34.2, saturation: 'medium', trend: [1200, 2400, 3800, 5200, 6100, 7300, 8000, 8420], trendColorVar: 'success', hot: true },
  { id: '2', name: 'Renda Extra Online', category: 'Finanças', avgVph: 6100, totalChannels: 891, totalVideos: '45.2K', growth: 18.5, saturation: 'high', trend: [3200, 3800, 4200, 4800, 5100, 5600, 5900, 6100], trendColorVar: 'warning', hot: true },
  { id: '3', name: 'Saúde Mental', category: 'Saúde', avgVph: 5200, totalChannels: 567, totalVideos: '28.7K', growth: 22.1, saturation: 'medium', trend: [2100, 2800, 3200, 3900, 4200, 4600, 5000, 5200], trendColorVar: 'success', hot: false },
  { id: '4', name: 'Minecraft Mods', category: 'Gaming', avgVph: 4800, totalChannels: 1203, totalVideos: '89.1K', growth: -3.2, saturation: 'high', trend: [5400, 5200, 5000, 4900, 4800, 4700, 4750, 4800], trendColorVar: 'destructive', hot: false },
  { id: '5', name: 'Cozinha Vegana', category: 'Culinária', avgVph: 3900, totalChannels: 234, totalVideos: '8.9K', growth: 45.8, saturation: 'low', trend: [800, 1200, 1800, 2400, 2900, 3200, 3600, 3900], trendColorVar: 'success', hot: true },
  { id: '6', name: 'Day Trade Cripto', category: 'Finanças', avgVph: 3400, totalChannels: 456, totalVideos: '22.3K', growth: -8.7, saturation: 'high', trend: [4200, 4000, 3800, 3600, 3500, 3400, 3350, 3400], trendColorVar: 'destructive', hot: false },
  { id: '7', name: 'Automação Residencial', category: 'Tecnologia', avgVph: 2800, totalChannels: 128, totalVideos: '4.2K', growth: 62.3, saturation: 'low', trend: [400, 700, 1100, 1500, 1900, 2200, 2500, 2800], trendColorVar: 'success', hot: true },
  { id: '8', name: 'Estudo para Concursos', category: 'Educação', avgVph: 2100, totalChannels: 678, totalVideos: '34.5K', growth: 5.4, saturation: 'high', trend: [1800, 1850, 1900, 1950, 2000, 2050, 2080, 2100], trendColorVar: 'info', hot: false },
]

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

  const filteredNiches = mockNiches
    .filter(
      (n) =>
        n.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        n.category.toLowerCase().includes(searchQuery.toLowerCase())
    )
    .sort((a, b) => {
      if (sortBy === 'growth') return b.growth - a.growth
      if (sortBy === 'vph') return b.avgVph - a.avgVph
      const satOrder = { low: 0, medium: 1, high: 2 }
      return satOrder[a.saturation] - satOrder[b.saturation]
    })

  return (
    <div data-slot="explorar-nichos-page" className="flex flex-col gap-6">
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
            <p className="text-2xl font-bold text-foreground">4</p>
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
            <p className="text-2xl font-bold text-foreground">8</p>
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
            <p className="text-2xl font-bold text-foreground">+62.3%</p>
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

      <div data-slot="niche-grid" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {filteredNiches.map((niche) => (
          <div
            key={niche.id}
            data-slot="niche-card"
            className="group relative overflow-hidden rounded-xl border border-border bg-surface-raised p-5 transition-colors hover:border-primary/20"
          >
            {niche.hot && (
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
                  {niche.avgVph.toLocaleString('pt-BR')}
                </span>
              </div>
              <Sparkline
                data={niche.trend}
                width={72}
                height={32}
                color={TREND_COLOR_MAP[niche.trendColorVar] ?? 'var(--success)'}
              />
            </div>

            <div className="mt-4 grid grid-cols-3 gap-3 border-t border-border pt-4">
              <div className="flex flex-col gap-0.5">
                <span className="text-[10px] uppercase tracking-wider text-foreground-subtle">Canais</span>
                <span className="flex items-center gap-1 text-xs font-semibold text-foreground">
                  <Users className="size-3 text-foreground-subtle" />
                  {niche.totalChannels}
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="text-[10px] uppercase tracking-wider text-foreground-subtle">Vídeos</span>
                <span className="flex items-center gap-1 text-xs font-semibold text-foreground">
                  <Video className="size-3 text-foreground-subtle" />
                  {niche.totalVideos}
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
                className="flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-foreground-subtle transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Eye className="size-3.5" />
                Detalhes
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
