'use client'

import { useState, useEffect, useCallback } from 'react'
import { BookOpen, Copy, Check, Sparkles } from 'lucide-react'
import { cn } from '@/lib/utils'
import { getOutlierTitles, exportOutlierTitlesToCSV, type OutlierTitleItem, type OutlierFilters } from '@/lib/api/dashboard'
import { listChannels, type Channel } from '@/lib/api/channels'
import { toast } from '@/lib/utils/toast'
import { OutlierFiltersPanel } from './outlier-filters'
import { CardSkeleton } from './skeletons'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

export function BancoTitulos() {
  useLocale()
  const [titles, setTitles] = useState<OutlierTitleItem[]>([])
  const [channels, setChannels] = useState<Channel[]>([])
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [copiedId, setCopiedId] = useState<string | null>(null)
  const [filters, setFilters] = useState<OutlierFilters>({
    sort_by: 'last_vph',
    sort_order: 'desc',
    limit: 100,
  })

  const fetchTitles = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getOutlierTitles(filters)
      setTitles(res)
    } catch (e) {
      const msg = e instanceof Error ? e.message : t('pages.bancoTitulos.loadError', 'Erro ao carregar títulos')
      setError(msg)
      toast.error(t('pages.bancoTitulos.loadError', 'Erro ao carregar títulos'), { description: msg })
    } finally {
      setLoading(false)
    }
  }, [filters])

  const fetchChannels = useCallback(async () => {
    try {
      const res = await listChannels()
      setChannels(res)
    } catch {
      // Silently fail - filters will work without channel list
    }
  }, [])

  useEffect(() => {
    fetchChannels()
  }, [fetchChannels])

  useEffect(() => {
    fetchTitles()
  }, [fetchTitles])

  const handleApplyFilters = () => {
    fetchTitles()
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
      await exportOutlierTitlesToCSV(filters)
      toast.success(t('pages.bancoTitulos.exportSuccess', 'CSV exportado com sucesso!'))
    } catch (e) {
      const msg = e instanceof Error ? e.message : t('pages.bancoTitulos.exportError', 'Erro ao exportar CSV')
      toast.error(t('pages.bancoTitulos.exportError', 'Erro ao exportar CSV'), { description: msg })
    } finally {
      setExporting(false)
    }
  }

  const handleCopy = async (title: string, id: string) => {
    try {
      await navigator.clipboard.writeText(title)
      setCopiedId(id)
      toast.success('Título copiado!')
      setTimeout(() => setCopiedId(null), 2000)
    } catch {
      toast.error(t('pages.bancoTitulos.copyError', 'Erro ao copiar'))
    }
  }

  const filteredTitles = titles

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return '-'
    return new Date(dateStr).toLocaleDateString('pt-BR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    })
  }

  const formatNumber = (n: number | null) => {
    if (n == null) return '-'
    if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`
    if (n >= 1000) return `${(n / 1000).toFixed(1)}K`
    return n.toString()
  }

  return (
    <div data-slot="banco-titulos-page" className="flex flex-col gap-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-end">
        <span className="text-xs text-foreground-subtle bg-surface-raised px-2 py-1 rounded">
          {titles.length} títulos
        </span>
      </div>

      {/* Filtros Avançados */}
      <OutlierFiltersPanel
        channels={(Array.isArray(channels) ? channels : []).map(c => ({ id: c.id, title: c.title || 'Canal sem título' }))}
        filters={filters}
        onFiltersChange={setFilters}
        onApplyFilters={handleApplyFilters}
        onResetFilters={handleResetFilters}
        onExportCSV={handleExportCSV}
        isLoading={loading}
        isExporting={exporting}
      />

      {/* Loading */}
      {loading && (
        <div className="flex items-center justify-center py-12">
          <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
        </div>
      )}

      {/* Error */}
      {!loading && error && (
        <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-center">
          <p className="text-sm text-destructive">{error}</p>
          <button
            onClick={fetchTitles}
            className="mt-2 text-xs font-medium text-brand hover:underline"
          >
            Tentar novamente
          </button>
        </div>
      )}

      {/* Lista de Títulos */}
      {!loading && !error && filteredTitles.length === 0 && (
        <div className="rounded-xl border border-border bg-surface-raised p-8 text-center card-neon">
          <Sparkles className="mx-auto size-8 text-foreground-subtle" />
          <h3 className="mt-4 text-sm font-medium text-foreground">{t('pages.bancoTitulos.noTitlesFound', 'Nenhum título encontrado')}</h3>
          <p className="mt-1 text-xs text-foreground-subtle max-w-md mx-auto">
            {titles.length === 0 && !loading
              ? t('pages.bancoTitulos.noTitlesWithFilters', 'Nenhum título encontrado com os Filtros atuais')
              : t('pages.bancoTitulos.noTitlesHint', 'Os títulos vêm dos canais que adicionou no Rastreador de Canais (vídeos que viralizaram). Os dados são atualizados automaticamente; se estiver vazio, aguarde o próximo processamento.')}
          </p>
          {channels.length === 0 && (
            <p className="mt-3 text-xs text-brand font-medium">
              {t('pages.bancoTitulos.addChannelsHint', 'Adicione canais no Rastreador de Canais para começar a ver títulos aqui.')}
            </p>
          )}
        </div>
      )}

      {!loading && !error && filteredTitles.length > 0 && (
        <div className="grid gap-3">
          {filteredTitles.map((title) => (
            <div
              key={title.id}
              className="group flex items-start gap-3 rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:border-brand/50 hover:shadow-md hover:-translate-y-0.5"
            >
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-foreground leading-relaxed">
                  {title.title}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-foreground-subtle">
                  <span className="truncate">{title.channel_title || 'Canal desconhecido'}</span>
                  <span className="text-border">•</span>
                  <span>{formatDate(title.published_at)}</span>
                  <span className="text-border">•</span>
                  <span className="text-brand">{formatNumber(title.total_views)} views</span>
                  <span className="text-border">•</span>
                  <span className="text-success">{formatNumber(title.last_vph)} VPH</span>
                  {title.is_short && (
                    <>
                      <span className="text-border">•</span>
                      <span className="rounded bg-warning/10 px-1.5 py-0.5 text-warning">Short</span>
                    </>
                  )}
                </div>
              </div>
              <button
                onClick={() => handleCopy(title.title, title.id)}
                className={cn(
                  'shrink-0 rounded-lg p-2 transition-all duration-200 hover:scale-110',
                  copiedId === title.id
                    ? 'bg-success/10 text-success scale-110'
                    : 'text-foreground-subtle hover:text-foreground hover:bg-accent'
                )}
                title={t('pages.bancoTitulos.copyTitle', 'Copiar título')}
              >
                {copiedId === title.id ? (
                  <Check className="size-4" />
                ) : (
                  <Copy className="size-4" />
                )}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
