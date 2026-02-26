'use client'

import { useState, useEffect, useMemo } from 'react'
import { useSearchParams } from 'next/navigation'
import { ExternalLink, Filter, Loader2, Search, Star } from 'lucide-react'
import { searchVideosLive, type ScrapedVideoItem } from '@/lib/api/dashboard'
import { incrementValidationSearch, toggleOutlierFavorite } from '@/lib/api/starter'
import { cn } from '@/lib/utils'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const YOUTUBE_WATCH = 'https://www.youtube.com/watch?v='
const DEFAULT_THUMB = (videoId: string) => `https://img.youtube.com/vi/${videoId}/mqdefault.jpg`

function VideoCard({
  v,
  launchId,
  onFavoriteChange,
}: {
  v: ScrapedVideoItem
  launchId?: string
  onFavoriteChange?: () => void
}) {
  const [favLoading, setFavLoading] = useState(false)
  const title = (v.title || t('pages.videos.noTitle', 'Sem título')).slice(0, 70)
  const channel = (v.channel_title || '—').slice(0, 40)
  const views = v.view_count_text || '—'
  const thumb = v.thumbnail_url || DEFAULT_THUMB(v.video_id)
  const isOutlier = v.is_outlier ?? false
  const isFavorited = v.is_favorited ?? false
  const magicScore = v.magic_score ?? null

  const handleFavoriteClick = async (e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    if (!launchId || favLoading) return
    setFavLoading(true)
    try {
      await toggleOutlierFavorite(launchId, v.video_id)
      onFavoriteChange?.()
    } finally {
      setFavLoading(false)
    }
  }

  return (
    <a
      href={`${YOUTUBE_WATCH}${v.video_id}`}
      target="_blank"
      rel="noopener noreferrer"
      className="group flex flex-col overflow-hidden rounded-xl border border-border bg-surface-raised transition-colors hover:border-brand/40 hover:bg-surface-raised/80"
    >
      <div className="relative aspect-video w-full shrink-0 bg-muted">
        <img src={thumb} alt="" className="h-full w-full object-cover" />
        {isOutlier && (
          <span
            className="absolute left-2 top-2 rounded bg-amber-500/90 px-1.5 py-0.5 text-xs font-medium text-white"
            title={t('pages.videos.outlierBadgeHint', 'Vídeo furou a bolha: views > subs × 10')}
          >
            🔥 OUTLIER
          </span>
        )}
        {(v.is_short ?? false) && (
          <span
            className="absolute right-2 top-2 rounded bg-violet-500/90 px-1.5 py-0.5 text-xs font-medium text-white"
            title={t('pages.videos.shortBadge', 'Shorts (≤60s)')}
          >
            SHORTS
          </span>
        )}
      </div>
      <div className="flex flex-1 flex-col p-3">
        <p
          className="min-w-0 flex-1 truncate text-sm font-medium text-foreground group-hover:text-brand"
          title={v.title || undefined}
        >
          {title}
          {title.length >= 70 ? '…' : ''}
        </p>
        <p className="mt-0.5 truncate text-xs text-foreground-subtle">{channel}</p>
        <p className="mt-1 text-xs text-foreground-subtle">{views}</p>
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          {magicScore != null && (
            <span
              className="rounded bg-brand/20 px-2 py-0.5 text-xs font-medium text-brand"
              title={t('pages.videos.magicScoreHint', 'Magic Score: potencial da keyword (0-100)')}
            >
              {magicScore}
            </span>
          )}
          {launchId && (
            <button
              type="button"
              onClick={handleFavoriteClick}
              disabled={favLoading}
              className={cn(
                'ml-auto flex items-center gap-1 rounded px-2 py-0.5 text-xs transition-colors',
                isFavorited ? 'bg-amber-500/20 text-amber-600' : 'text-muted-foreground hover:bg-muted hover:text-foreground'
              )}
              title={
                isFavorited
                  ? t('pages.videos.unfavorite', 'Remover dos favoritos')
                  : t('pages.videos.favoriteOutlier', 'Favoritar')
              }
            >
              <Star className={cn('size-3.5', isFavorited && 'fill-current')} />
              {favLoading ? <Loader2 className="size-3 animate-spin" /> : null}
            </button>
          )}
          {!launchId && (
            <span className="ml-auto flex items-center gap-1 text-xs text-muted-foreground">
              <ExternalLink className="size-3" />
              {t('pages.videos.viewOnYouTube', 'Ver no YouTube')}
            </span>
          )}
        </div>
      </div>
    </a>
  )
}

export function VideoSearchLive({ initialQuery = '' }: { initialQuery?: string } = {}) {
  useLocale()
  const searchParams = useSearchParams()
  const launchId = searchParams.get('launch_id') ?? ''

  const [searchInput, setSearchInput] = useState(initialQuery)
  const [appliedQuery, setAppliedQuery] = useState('')
  const [videos, setVideos] = useState<ScrapedVideoItem[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [country, setCountry] = useState('BR')

  useEffect(() => {
    if (initialQuery) setSearchInput(initialQuery)
  }, [initialQuery])

  const [nextToken, setNextToken] = useState<string | null>(null)
  const [loadingMore, setLoadingMore] = useState(false)

  // Filtros (client-side)
  const [filterType, setFilterType] = useState<'all' | 'videos' | 'shorts'>('all')
  const [minViews, setMinViews] = useState<string>('')
  const [maxViews, setMaxViews] = useState<string>('')
  const [showFilters, setShowFilters] = useState(false)

  const filteredVideos = useMemo(() => {
    let list = videos
    if (filterType === 'videos') list = list.filter((v) => !(v.is_short ?? false))
    if (filterType === 'shorts') list = list.filter((v) => v.is_short ?? false)
    const min = minViews.trim() ? parseInt(minViews, 10) : null
    const max = maxViews.trim() ? parseInt(maxViews, 10) : null
    if (min != null && !isNaN(min)) list = list.filter((v) => (v.view_count ?? 0) >= min)
    if (max != null && !isNaN(max)) list = list.filter((v) => (v.view_count ?? 0) <= max)
    return list
  }, [videos, filterType, minViews, maxViews])

  useEffect(() => {
    if (!initialQuery?.trim()) return
    setSearchInput(initialQuery)
    setAppliedQuery(initialQuery)
    setLoading(true)
    setError(null)
    setNextToken(null)
    searchVideosLive(initialQuery.trim(), {
      country: country || undefined,
      limit: 50,
      launch_id: launchId || undefined,
    })
      .then((res) => {
        setVideos(res.videos)
        setNextToken(res.next_token)
        if (launchId) incrementValidationSearch(launchId).catch(() => {})
      })
      .catch((e) => {
        setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
        setVideos([])
        setNextToken(null)
      })
      .finally(() => setLoading(false))
  }, [initialQuery, country, launchId])

  const handleSearch = async () => {
    const q = searchInput.trim()
    if (!q) return
    setAppliedQuery(q)
    setLoading(true)
    setError(null)
    setNextToken(null)
    try {
      const res = await searchVideosLive(q, {
        country: country || undefined,
        limit: 50,
        launch_id: launchId || undefined,
      })
      setVideos(res.videos)
      setNextToken(res.next_token)
      if (launchId) {
        try {
          await incrementValidationSearch(launchId)
        } catch {
          // ignore
        }
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
      setVideos([])
      setNextToken(null)
    } finally {
      setLoading(false)
    }
  }

  const handleLoadMore = async () => {
    if (!nextToken || !appliedQuery.trim() || loadingMore) return
    setLoadingMore(true)
    try {
      const res = await searchVideosLive(appliedQuery, {
        country: country || undefined,
        limit: 50,
        launch_id: launchId || undefined,
        continuation: nextToken,
      })
      setVideos((prev) => {
        const seen = new Set(prev.map((v) => v.video_id))
        const newOnes = res.videos.filter((v) => !seen.has(v.video_id))
        return [...prev, ...newOnes]
      })
      setNextToken(res.next_token)
    } catch (e) {
      setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
    } finally {
      setLoadingMore(false)
    }
  }

  const refreshVideos = async () => {
    if (!appliedQuery.trim()) return
    setLoading(true)
    setNextToken(null)
    try {
      const res = await searchVideosLive(appliedQuery, {
        country: country || undefined,
        limit: 50,
        launch_id: launchId || undefined,
      })
      setVideos(res.videos)
      setNextToken(res.next_token)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1 space-y-1.5">
          <label htmlFor="live-search" className="block text-sm font-medium text-foreground">
            {t('pages.niches.searchKeywords', 'Buscar por keyword')}
          </label>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-foreground-subtle" />
            <input
              id="live-search"
              type="text"
              placeholder={t('pages.niches.searchPlaceholderLive', 'Ex: investir com pouco dinheiro, review IA...')}
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              disabled={loading}
              className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 pl-10 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
            />
          </div>
        </div>
        <div className="space-y-1.5">
          <label htmlFor="live-country" className="block text-sm font-medium text-foreground">
            {t('pages.videos.countryLabel', 'País')}
          </label>
          <select
            id="live-country"
            value={country}
            onChange={(e) => setCountry(e.target.value)}
            disabled={loading}
            className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
          >
            <option value="BR">BR</option>
            <option value="US">US</option>
            <option value="PT">PT</option>
            <option value="ES">ES</option>
          </select>
        </div>
        <button
          type="button"
          onClick={handleSearch}
          disabled={loading || !searchInput.trim()}
          className="flex items-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-medium text-brand-foreground hover:bg-brand/90 disabled:opacity-60"
        >
          {loading ? <Loader2 className="size-4 animate-spin" /> : <Search className="size-4" />}
          {t('pages.videos.searchLabel', 'Buscar')}
        </button>
      </div>

      <p className="text-sm text-foreground-subtle">
        {t('pages.niches.liveSearchHint', 'Busca em tempo real no YouTube. Não salva no banco. Cada busca conta para a Tarefa 1.2.')}
      </p>

      {error && <p className="text-sm text-destructive">{error}</p>}

      {loading && videos.length === 0 ? (
        <div className="flex items-center justify-center gap-2 py-12">
          <Loader2 className="size-6 animate-spin text-muted-foreground" />
          <span className="text-sm text-muted-foreground">{t('pages.niches.searchingYouTube', 'Buscando no YouTube...')}</span>
        </div>
      ) : appliedQuery && videos.length === 0 ? (
        <p className="py-8 text-center text-sm text-foreground-subtle">
          {t('pages.niches.noResultsForQuery', 'Nenhum resultado para "{{query}}". Tente outro termo.').replace(
            '{{query}}',
            appliedQuery
          )}
        </p>
      ) : videos.length > 0 ? (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-foreground-subtle">
              {filteredVideos.length === videos.length
                ? t('pages.videos.scrapedCount', '{{count}} vídeo(s) raspado(s)').replace('{{count}}', String(videos.length))
                : t('pages.videos.filteredCount', '{{shown}} de {{total}} vídeo(s)').replace('{{shown}}', String(filteredVideos.length)).replace('{{total}}', String(videos.length))}
            </p>
            <button
              type="button"
              onClick={() => setShowFilters((s) => !s)}
              className={cn(
                'flex items-center gap-1.5 rounded px-2 py-1 text-xs font-medium transition-colors',
                (filterType !== 'all' || minViews || maxViews) ? 'bg-brand/20 text-brand' : 'text-muted-foreground hover:bg-muted hover:text-foreground'
              )}
            >
              <Filter className="size-3.5" />
              {t('pages.videos.filters', 'Filtros')}
            </button>
          </div>
          {showFilters && (
            <div className="space-y-2">
              <div className="flex flex-wrap gap-4 rounded-lg border border-border bg-muted/30 p-3">
                <div className="space-y-1">
                <label className="block text-xs font-medium text-foreground-subtle">{t('pages.videos.filterType', 'Tipo')}</label>
                <select
                  value={filterType}
                  onChange={(e) => setFilterType(e.target.value as 'all' | 'videos' | 'shorts')}
                  className="rounded border border-border bg-surface px-2 py-1.5 text-sm"
                >
                  <option value="all">{t('pages.videos.filterAll', 'Todos')}</option>
                  <option value="videos">{t('pages.videos.filterVideos', 'Só vídeos longos')}</option>
                  <option value="shorts">{t('pages.videos.filterShorts', 'Só Shorts')}</option>
                </select>
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-foreground-subtle">{t('pages.videos.minViews', 'Mín. views')}</label>
                <input
                  type="number"
                  placeholder="ex: 1000"
                  value={minViews}
                  onChange={(e) => setMinViews(e.target.value)}
                  min={0}
                  className="w-28 rounded border border-border bg-surface px-2 py-1.5 text-sm"
                />
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-foreground-subtle">{t('pages.videos.maxViews', 'Máx. views')}</label>
                <input
                  type="number"
                  placeholder="ex: 1000000"
                  value={maxViews}
                  onChange={(e) => setMaxViews(e.target.value)}
                  min={0}
                  className="w-28 rounded border border-border bg-surface px-2 py-1.5 text-sm"
                />
                </div>
              </div>
              <p className="text-xs text-muted-foreground">
                {t('pages.videos.filtersHint', 'Inscritos não disponível na busca em tempo real.')}
              </p>
            </div>
          )}
          {filteredVideos.length === 0 ? (
            <p className="py-8 text-center text-sm text-foreground-subtle">
              {t('pages.videos.noVideosForFilters', 'Nenhum vídeo para os filtros selecionados. Tente outro país, nicho ou busca.')}
            </p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {filteredVideos.map((v) => (
                <VideoCard
                  key={v.video_id}
                  v={v}
                  launchId={launchId || undefined}
                  onFavoriteChange={launchId ? refreshVideos : undefined}
                />
              ))}
            </div>
          )}
          {nextToken && (
            <div className="flex justify-center pt-4">
              <button
                type="button"
                onClick={handleLoadMore}
                disabled={loadingMore}
                className="flex items-center gap-2 rounded-lg border border-border bg-surface px-4 py-2.5 text-sm font-medium text-foreground hover:bg-muted disabled:opacity-60"
              >
                {loadingMore ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : null}
                {t('pages.videos.loadMore', 'Carregar mais')}
              </button>
            </div>
          )}
        </>
      ) : null}
    </div>
  )
}
