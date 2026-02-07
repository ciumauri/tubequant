'use client'

import { useState, useEffect, useCallback } from 'react'
import { BookOpen, Copy, Check, Search, Sparkles, Filter, ExternalLink } from 'lucide-react'
import { cn } from '@/lib/utils'
import { getOutlierTitles, type OutlierTitleItem } from '@/lib/api/dashboard'
import { toast } from '@/lib/utils/toast'

export function BancoTitulos() {
  const [titles, setTitles] = useState<OutlierTitleItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [copiedId, setCopiedId] = useState<string | null>(null)
  const [filter, setFilter] = useState<'all' | 'shorts' | 'longs'>('all')

  const fetchTitles = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getOutlierTitles()
      setTitles(res)
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Erro ao carregar títulos'
      setError(msg)
      toast.error('Erro ao carregar títulos', { description: msg })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchTitles()
  }, [fetchTitles])

  const handleCopy = async (title: string, id: string) => {
    try {
      await navigator.clipboard.writeText(title)
      setCopiedId(id)
      toast.success('Título copiado!')
      setTimeout(() => setCopiedId(null), 2000)
    } catch {
      toast.error('Erro ao copiar')
    }
  }

  const filteredTitles = titles
    .filter((t) => {
      if (filter === 'shorts') return t.is_short
      if (filter === 'longs') return !t.is_short
      return true
    })
    .filter(
      (t) =>
        t.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (t.channel_title?.toLowerCase() || '').includes(searchQuery.toLowerCase())
    )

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
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-lg font-semibold text-foreground md:text-xl flex items-center gap-2">
            <BookOpen className="size-5 text-brand" />
            Banco de Títulos Outliers
          </h1>
          <p className="mt-1 text-sm text-foreground-subtle">
            Inspire-se com títulos de vídeos que viralizaram
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-foreground-subtle bg-surface-raised px-2 py-1 rounded">
            {titles.length} títulos
          </span>
        </div>
      </div>

      {/* Filtros e Busca */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-foreground-subtle" />
          <input
            type="text"
            placeholder="Buscar títulos ou canais..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface px-9 py-2 text-sm text-foreground placeholder:text-foreground-subtle focus:outline-none focus:ring-2 focus:ring-brand"
          />
        </div>
        <div className="flex items-center gap-1 rounded-lg border border-border bg-surface p-1">
          <Filter className="size-4 text-foreground-subtle mx-2" />
          {(['all', 'shorts', 'longs'] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={cn(
                'px-3 py-1.5 text-xs font-medium rounded-md transition-colors',
                filter === f
                  ? 'bg-brand text-brand-foreground'
                  : 'text-foreground-subtle hover:text-foreground hover:bg-accent'
              )}
            >
              {f === 'all' && 'Todos'}
              {f === 'shorts' && 'Shorts'}
              {f === 'longs' && 'Vídeos Longos'}
            </button>
          ))}
        </div>
      </div>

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
        <div className="rounded-xl border border-border bg-surface-raised p-8 text-center">
          <Sparkles className="mx-auto size-8 text-foreground-subtle" />
          <h3 className="mt-4 text-sm font-medium text-foreground">Nenhum título encontrado</h3>
          <p className="mt-1 text-xs text-foreground-subtle">
            {searchQuery
              ? 'Tente ajustar sua busca ou filtros'
              : 'Aguarde o próximo processamento de outliers para ver títulos aqui'}
          </p>
        </div>
      )}

      {!loading && !error && filteredTitles.length > 0 && (
        <div className="grid gap-3">
          {filteredTitles.map((title) => (
            <div
              key={title.id}
              className="group flex items-start gap-3 rounded-xl border border-border bg-surface-raised p-4 transition-colors hover:border-brand/30"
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
                  'shrink-0 rounded-lg p-2 transition-colors',
                  copiedId === title.id
                    ? 'bg-success/10 text-success'
                    : 'text-foreground-subtle hover:text-foreground hover:bg-accent'
                )}
                title="Copiar título"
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
