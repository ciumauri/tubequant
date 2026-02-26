'use client'

import { useState, useEffect } from 'react'
import { useSearchParams } from 'next/navigation'
import { ExternalLink, Loader2, Search, Star } from 'lucide-react'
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

  useEffect(() => {
    if (!initialQuery?.trim()) return
    setSearchInput(initialQuery)
    setAppliedQuery(initialQuery)
    setLoading(true)
    setError(null)
    searchVideosLive(initialQuery.trim(), {
      country: country || undefined,
      limit: 40,
      launch_id: launchId || undefined,
    })
      .then((results) => {
        setVideos(results)
        if (launchId) incrementValidationSearch(launchId).catch(() => {})
      })
      .catch((e) => {
        setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
        setVideos([])
      })
      .finally(() => setLoading(false))
  }, [initialQuery, country, launchId])

  const handleSearch = async () => {
    const q = searchInput.trim()
    if (!q) return
    setAppliedQuery(q)
    setLoading(true)
    setError(null)
    try {
      const results = await searchVideosLive(q, {
        country: country || undefined,
        limit: 40,
        launch_id: launchId || undefined,
      })
      setVideos(results)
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
    } finally {
      setLoading(false)
    }
  }

  const refreshVideos = async () => {
    if (!appliedQuery.trim()) return
    setLoading(true)
    try {
      const results = await searchVideosLive(appliedQuery, {
        country: country || undefined,
        limit: 40,
        launch_id: launchId || undefined,
      })
      setVideos(results)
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
          <p className="text-sm text-foreground-subtle">
            {t('pages.videos.scrapedCount', '{{count}} vídeo(s) raspado(s)').replace('{{count}}', String(videos.length))}
          </p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {videos.map((v) => (
              <VideoCard
                key={v.video_id}
                v={v}
                launchId={launchId || undefined}
                onFavoriteChange={launchId ? refreshVideos : undefined}
              />
            ))}
          </div>
        </>
      ) : null}
    </div>
  )
}
