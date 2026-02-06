'use client'

import { useState } from 'react'
import {
  Search,
  Plus,
  ArrowUpRight,
  ArrowDownRight,
  ExternalLink,
  MoreHorizontal,
  Users,
  Eye,
  Star,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { Sparkline } from './sparkline'

interface TrackedChannel {
  id: string
  name: string
  handle: string
  avatar: string
  subscribers: string
  totalVideos: number
  avgVph: number
  vphChange: number
  weeklyViews: string
  weeklyViewsChange: number
  lastUpload: string
  trend: number[]
  status: 'active' | 'inactive' | 'growing'
}

const mockChannels: TrackedChannel[] = [
  { id: '1', name: 'Tech Insider BR', handle: '@techinsiderbr', avatar: 'TI', subscribers: '1.2M', totalVideos: 847, avgVph: 9200, vphChange: 15.3, weeklyViews: '2.4M', weeklyViewsChange: 22.1, lastUpload: '2h atrás', trend: [6200, 7100, 7800, 8200, 8600, 8900, 9100, 9200], status: 'growing' },
  { id: '2', name: 'Finanças Pro', handle: '@financaspro', avatar: 'FP', subscribers: '890K', totalVideos: 523, avgVph: 6800, vphChange: 8.7, weeklyViews: '1.8M', weeklyViewsChange: 12.4, lastUpload: '6h atrás', trend: [5400, 5800, 6000, 6200, 6400, 6600, 6700, 6800], status: 'active' },
  { id: '3', name: 'Dev Samurai', handle: '@devsamurai', avatar: 'DS', subscribers: '450K', totalVideos: 312, avgVph: 5100, vphChange: -2.4, weeklyViews: '780K', weeklyViewsChange: -5.1, lastUpload: '1d atrás', trend: [5600, 5500, 5400, 5300, 5200, 5150, 5120, 5100], status: 'inactive' },
  { id: '4', name: 'Corpo em Forma', handle: '@corpoemforma', avatar: 'CF', subscribers: '2.1M', totalVideos: 1240, avgVph: 7400, vphChange: 28.6, weeklyViews: '3.2M', weeklyViewsChange: 31.2, lastUpload: '4h atrás', trend: [4200, 4800, 5400, 5900, 6400, 6800, 7100, 7400], status: 'growing' },
  { id: '5', name: 'GameZone BR', handle: '@gamezonebr', avatar: 'GZ', subscribers: '670K', totalVideos: 891, avgVph: 4200, vphChange: 3.1, weeklyViews: '950K', weeklyViewsChange: 1.8, lastUpload: '12h atrás', trend: [3900, 4000, 4050, 4100, 4100, 4150, 4180, 4200], status: 'active' },
  { id: '6', name: 'Grow Tube', handle: '@growtube', avatar: 'GT', subscribers: '340K', totalVideos: 198, avgVph: 3600, vphChange: 42.5, weeklyViews: '520K', weeklyViewsChange: 38.9, lastUpload: '8h atrás', trend: [1200, 1600, 2100, 2500, 2900, 3200, 3400, 3600], status: 'growing' },
]

const statusConfig: Record<
  'active' | 'inactive' | 'growing',
  { label: string; className: string }
> = {
  active: { label: 'Ativo', className: 'text-info bg-info/10' },
  inactive: { label: 'Inativo', className: 'text-foreground-subtle bg-surface-overlay' },
  growing: { label: 'Crescendo', className: 'text-success bg-primary-glow' },
}

export function RastreadorCanais() {
  const [searchQuery, setSearchQuery] = useState('')

  const filteredChannels = mockChannels.filter(
    (ch) =>
      ch.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      ch.handle.toLowerCase().includes(searchQuery.toLowerCase())
  )

  return (
    <div data-slot="rastreador-canais-page" className="flex flex-col gap-6">
      <div data-slot="tracker-stats" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
            <Users className="size-5 text-success" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Canais Rastreados</p>
            <p className="text-2xl font-bold text-foreground">6</p>
          </div>
        </div>
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-info/10">
            <ArrowUpRight className="size-5 text-info" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">VPH Médio Geral</p>
            <p className="text-2xl font-bold text-foreground">6.050</p>
          </div>
        </div>
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-warning/10">
            <Eye className="size-5 text-warning" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Views Semanais</p>
            <p className="text-2xl font-bold text-foreground">9.7M</p>
          </div>
        </div>
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
            <Star className="size-5 text-success" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Em Crescimento</p>
            <p className="text-2xl font-bold text-foreground">3</p>
          </div>
        </div>
      </div>

      <div data-slot="tracker-controls" className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative max-w-sm flex-1">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-foreground-subtle" />
          <input
            type="text"
            placeholder="Buscar canais..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface-raised py-2.5 pl-10 pr-4 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
          />
        </div>
        <button
          type="button"
          className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <Plus className="size-4" />
          Adicionar Canal
        </button>
      </div>

      <div data-slot="channel-table" className="overflow-hidden rounded-xl border border-border bg-surface-raised">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[800px]">
            <thead>
              <tr className="border-b border-border">
                <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Canal</th>
                <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Status</th>
                <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Inscritos</th>
                <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">VPH Médio</th>
                <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Views / Semana</th>
                <th className="px-5 py-3 text-center text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Tendência</th>
                <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Ações</th>
              </tr>
            </thead>
            <tbody>
              {filteredChannels.map((channel, idx) => (
                <tr
                  key={channel.id}
                  data-slot="channel-row"
                  className={cn(
                    'group transition-colors hover:bg-accent/50',
                    idx !== filteredChannels.length - 1 && 'border-b border-border'
                  )}
                >
                  <td className="px-5 py-4">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-surface-overlay text-xs font-bold text-foreground">
                        {channel.avatar}
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-foreground">{channel.name}</p>
                        <p className="text-[11px] text-foreground-subtle">{channel.handle}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-4">
                    <span
                      className={cn(
                        'inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider',
                        statusConfig[channel.status].className
                      )}
                    >
                      {statusConfig[channel.status].label}
                    </span>
                  </td>
                  <td className="px-5 py-4 text-right">
                    <span className="text-sm font-medium tabular-nums text-foreground">{channel.subscribers}</span>
                  </td>
                  <td className="px-5 py-4 text-right">
                    <div className="flex flex-col items-end gap-0.5">
                      <span className="text-sm font-bold tabular-nums text-foreground">
                        {channel.avgVph.toLocaleString('pt-BR')}
                      </span>
                      <span
                        className={cn(
                          'flex items-center gap-0.5 text-[11px] font-semibold',
                          channel.vphChange >= 0 ? 'text-success' : 'text-destructive'
                        )}
                      >
                        {channel.vphChange >= 0 ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}
                        {channel.vphChange >= 0 ? '+' : ''}
                        {channel.vphChange}%
                      </span>
                    </div>
                  </td>
                  <td className="px-5 py-4 text-right">
                    <div className="flex flex-col items-end gap-0.5">
                      <span className="text-sm font-medium tabular-nums text-foreground">{channel.weeklyViews}</span>
                      <span
                        className={cn(
                          'flex items-center gap-0.5 text-[11px] font-semibold',
                          channel.weeklyViewsChange >= 0 ? 'text-success' : 'text-destructive'
                        )}
                      >
                        {channel.weeklyViewsChange >= 0 ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}
                        {channel.weeklyViewsChange >= 0 ? '+' : ''}
                        {channel.weeklyViewsChange}%
                      </span>
                    </div>
                  </td>
                  <td className="px-5 py-4">
                    <div className="flex justify-center">
                      <Sparkline
                        data={channel.trend}
                        width={80}
                        height={28}
                        color={channel.vphChange >= 0 ? 'var(--success)' : 'var(--destructive)'}
                      />
                    </div>
                  </td>
                  <td className="px-5 py-4">
                    <div className="flex items-center justify-end gap-1">
                      <button
                        type="button"
                        aria-label={`Ver canal ${channel.name}`}
                        className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <Eye className="size-4" />
                      </button>
                      <a
                        href="#"
                        aria-label={`Abrir ${channel.name} no YouTube`}
                        className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <ExternalLink className="size-4" />
                      </a>
                      <button
                        type="button"
                        aria-label={`Mais opções para ${channel.name}`}
                        className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <MoreHorizontal className="size-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {filteredChannels.length === 0 && (
          <div className="flex flex-col items-center gap-3 py-12">
            <Users className="size-8 text-foreground-subtle" />
            <p className="text-sm text-foreground-subtle">Nenhum canal encontrado</p>
          </div>
        )}
      </div>
    </div>
  )
}
