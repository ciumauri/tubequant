'use client'

import { useState, useEffect, useCallback } from 'react'
import { ExternalLink, Loader2 } from 'lucide-react'
import { cn } from '@/lib/utils'
import {
  getOutliers,
  exportOutliersToCSV,
  isApiAuthError,
  type OutlierVideoItem,
  type OutlierFilters,
} from '@/lib/api/dashboard'
import { listChannels } from '@/lib/api/channels'
import { OutlierFiltersPanel } from './outlier-filters'
import { CardSkeleton } from './skeletons'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const YOUTUBE_VIDEO_URL = 'https://www.youtube.com/watch?v='

function formatPublishedAgo(publishedAt: string | null): string {
  if (!publishedAt) return '—'
  const d = new Date(publishedAt)
  const now = new Date()
  const diffMs = now.getTime() - d.getTime()
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60))
  const diffDays = Math.floor(diffHours / 24)
  if (diffDays > 0) return `${diffDays}d`
  if (diffHours > 0) return `${diffHours}h`
  const diffMins = Math.floor(diffMs / (1000 * 60))
  return diffMins > 0 ? `${diffMins}min` : 'agora'
}

function vphLevel(vph: number | null): 'high' | 'very-high' | 'extreme' {
  if (vph == null || vph < 3000) return 'high'
  if (vph < 8000) return 'very-high'
  return 'extreme'
}

const vphBadgeVariants: Record<string, string> = {
  extreme: 'bg-success/15 text-success ring-1 ring-inset ring-success/30',
  'very-high': 'bg-info/15 text-info ring-1 ring-inset ring-info/30',
  high: 'bg-warning/15 text-warning ring-1 ring-inset ring-warning/30',
}

function ThumbnailPlaceholder({ title }: { title: string }) {
  const initials = title
    .split(' ')
    .slice(0, 2)
    .map((w) => w[0])
    .join('')
    .toUpperCase()

  return (
    <div
      data-slot="thumbnail"
      className="flex h-10 w-16 shrink-0 items-center justify-center rounded-md bg-surface-overlay text-[10px] font-bold text-foreground-subtle"
    >
      {initials}
    </div>
  )
}

function OutlierTableRoot({ children }: { children: React.ReactNode }) {
  return (
    <div
      data-slot="outlier-table"
      className="card-neon overflow-hidden rounded-xl bg-surface-raised transition-shadow duration-300 hover:shadow-(--neon-glow-strong)"
    >
      {children}
    </div>
  )
}

function OutlierTableHeader({ children }: { children: React.ReactNode }) {
  return (
    <div
      data-slot="outlier-table-header"
      className="flex items-center justify-between border-b border-border px-5 py-4"
    >
      {children}
    </div>
  )
}

function OutlierTableContent({ children }: { children: React.ReactNode }) {
  return (
    <div data-slot="outlier-table-content" className="overflow-x-auto">
      <table className="w-full min-w-[700px]">
        {children}
      </table>
    </div>
  )
}

interface OutlierTableProps {
  refreshTrigger?: number
}

export function OutlierTable({ refreshTrigger = 0 }: OutlierTableProps) {
  useLocale()
  const [outliers, setOutliers] = useState<OutlierVideoItem[]>([])
  const [channels, setChannels] = useState<Array<{ id: string; title: string }>>([])
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [filters, setFilters] = useState<OutlierFilters>({
    sort_by: 'last_vph',
    sort_order: 'desc',
    limit: 100,
  })

  const fetchOutliers = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getOutliers(filters)
      setOutliers(res)
    } catch (e) {
      if (isApiAuthError(e)) {
        setError(
          t(
            'dashboard.sessionExpiredOutliers',
            'Sessão expirada. Entre novamente para carregar os outliers.'
          )
        )
      } else {
        setError(e instanceof Error ? e.message : t('dashboard.summaryLoadError', 'Erro ao carregar'))
      }
    } finally {
      setLoading(false)
    }
  }, [filters])

  const fetchChannels = useCallback(async () => {
    try {
      const res = await listChannels()
      setChannels(res.map(c => ({ id: c.id, title: c.title || t('dashboard.noTitleChannel', 'Canal sem título') })))
    } catch {
      // Silently fail
    }
  }, [])

  useEffect(() => {
    fetchChannels()
  }, [fetchChannels])

  useEffect(() => {
    fetchOutliers()
  }, [fetchOutliers, refreshTrigger])

  const handleApplyFilters = () => {
    fetchOutliers()
  }

  const handleResetFilters = () => {
    setFilters({
      sort_by: 'last_vph',
      sort_order: 'desc',
      limit: 100,
    })
  }

  const handleExportCSV = async () => {
    setExporting(true)
    try {
      await exportOutliersToCSV(filters)
    } catch (e) {
      setError(e instanceof Error ? e.message : t('dashboard.exportCsvError', 'Erro ao exportar CSV'))
    } finally {
      setExporting(false)
    }
  }

  return (
    <OutlierTableRoot>
      <OutlierTableHeader>
        <div>
          <h2 className="text-base font-semibold text-foreground">{t('dashboard.outlierTitle', 'Outliers Detectados')}</h2>
          <p className="mt-0.5 text-xs text-foreground-subtle">
            {t('dashboard.outlierSubtitle', 'Vídeos com performance acima do esperado (VPH alto)')}
          </p>
        </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-primary-glow px-3 py-1 text-xs font-semibold text-success animate-pulse">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-brand" />
            {t('dashboard.outlierLive', 'Ao vivo')}
          </span>
      </OutlierTableHeader>

      <div className="px-5 py-4 border-b border-border">
        <OutlierFiltersPanel
          channels={channels}
          filters={filters}
          onFiltersChange={setFilters}
          onApplyFilters={handleApplyFilters}
          onResetFilters={handleResetFilters}
          onExportCSV={handleExportCSV}
          isLoading={loading}
          isExporting={exporting}
        />
      </div>

      <OutlierTableContent>
        <thead>
          <tr className="border-b border-border">
            <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('dashboard.tableVideo', 'Vídeo')}</th>
            <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('dashboard.tableChannel', 'Canal')}</th>
            <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('dashboard.tableVph', 'VPH')}</th>
            <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('dashboard.tableActions', 'Ações')}</th>
          </tr>
        </thead>
        <tbody>
          {loading ? (
            <tr>
              <td colSpan={4} className="px-5 py-10 text-center">
                <div className="flex items-center justify-center gap-2 text-foreground-subtle">
                  <Loader2 className="size-5 animate-spin" />
                  <span className="text-sm">{t('dashboard.outlierLoading', 'Carregando...')}</span>
                </div>
              </td>
            </tr>
          ) : error ? (
            <tr>
              <td colSpan={4} className="px-5 py-10 text-center text-sm text-foreground-subtle">
                {error}
              </td>
            </tr>
          ) : outliers.length === 0 ? (
            <tr>
              <td colSpan={4} className="px-5 py-10 text-center text-sm text-foreground-subtle">
                {t('dashboard.outlierEmpty', 'Nenhum outlier no momento. Os outliers aparecem quando o worker de análise estiver preenchendo VPH dos vídeos.')}
              </td>
            </tr>
          ) : (
              outliers.map((video, idx) => {
                const level = vphLevel(video.last_vph)
                return (
                  <tr
                    key={video.id}
                    data-slot="outlier-row"
                    className={cn(
                      'group transition-colors hover:bg-accent/50',
                      idx !== outliers.length - 1 && 'border-b border-border'
                    )}
                  >
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-3">
                        {video.thumbnail_url ? (
                          <img
                            src={video.thumbnail_url}
                            alt=""
                            className="h-10 w-16 shrink-0 rounded-md object-cover"
                          />
                        ) : (
                          <ThumbnailPlaceholder title={video.title ?? video.id} />
                        )}
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-foreground max-w-[280px]">{video.title ?? t('dashboard.outlierNoTitle', 'Sem título')}</p>
                          <p className="mt-0.5 text-[11px] text-foreground-subtle">{formatPublishedAgo(video.published_at)} {t('dashboard.outlierAgo', 'atrás')}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      <span className="text-sm text-foreground-subtle">{video.channel_title ?? video.channel_id}</span>
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <span
                        data-slot="vph-badge"
                        className={cn(
                          'inline-flex items-center rounded-full px-2.5 py-1 text-xs font-bold tabular-nums',
                          vphBadgeVariants[level]
                        )}
                      >
                        {(video.last_vph ?? 0).toLocaleString('pt-BR')}
                      </span>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center justify-end gap-1">
                        <a
                          href={`${YOUTUBE_VIDEO_URL}${video.id}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          aria-label={t('dashboard.outlierOpenYouTube', 'Abrir no YouTube')}
                          className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          <ExternalLink className="size-4" />
                        </a>
                      </div>
                    </td>
                  </tr>
                )
              })
          )}
        </tbody>
      </OutlierTableContent>
    </OutlierTableRoot>
  )
}
