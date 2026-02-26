'use client'

import { useState, useEffect, useMemo } from 'react'
import { useSearchParams } from 'next/navigation'
import { ExternalLink, Loader2, Flame, Star } from 'lucide-react'
import { getScrapedVideos, getScrapedVideosFilters, getScrapedNiches, getScrapedSubniches, type ScrapedVideoItem } from '@/lib/api/dashboard'
import { incrementValidationSearch } from '@/lib/api/starter'
import { cn } from '@/lib/utils'
import { toggleOutlierFavorite } from '@/lib/api/starter'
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
  const source = (v.source || '').trim() || 'trending'
  const thumb = v.thumbnail_url || DEFAULT_THUMB(v.video_id)
  const country = (v.country || '').toUpperCase()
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
        <img
          src={thumb}
          alt=""
          className="h-full w-full object-cover"
        />
        {country && (
          <span className="absolute right-2 top-2 rounded bg-black/70 px-1.5 py-0.5 text-xs font-medium text-white">
            {country}
          </span>
        )}
        {isOutlier && (
          <span className="absolute left-2 top-2 rounded bg-amber-500/90 px-1.5 py-0.5 text-xs font-medium text-white" title={t('pages.videos.outlierBadgeHint', 'Vídeo furou a bolha: views > subs × 10')}>
            🔥 OUTLIER
          </span>
        )}
      </div>
      <div className="flex flex-1 flex-col p-3">
        <div className="flex items-start justify-between gap-2">
          <p className="min-w-0 flex-1 truncate text-sm font-medium text-foreground group-hover:text-brand" title={v.title || undefined}>
            {title}{title.length >= 70 ? '…' : ''}
          </p>
        </div>
        <p className="mt-0.5 truncate text-xs text-foreground-subtle">{channel}</p>
        <p className="mt-1 text-xs text-foreground-subtle">{views}</p>
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          {magicScore != null && (
            <span className="rounded bg-brand/20 px-2 py-0.5 text-xs font-medium text-brand" title={t('pages.videos.magicScoreHint', 'Magic Score: potencial da keyword (0-100)')}>
              {magicScore}
            </span>
          )}
          <span className="rounded bg-muted px-2 py-0.5 text-xs text-muted-foreground" title={t('pages.videos.nicheLabel', 'Nicho / subnicho')}>
            {source}
          </span>
          {launchId && isOutlier && (
            <button
              type="button"
              onClick={handleFavoriteClick}
              disabled={favLoading}
              className={cn(
                'ml-auto flex items-center gap-1 rounded px-2 py-0.5 text-xs transition-colors',
                isFavorited ? 'bg-amber-500/20 text-amber-600' : 'text-muted-foreground hover:bg-muted hover:text-foreground'
              )}
              title={isFavorited ? t('pages.videos.unfavorite', 'Remover dos favoritos') : t('pages.videos.favoriteOutlier', 'Favoritar outlier')}
            >
              <Star className={cn('size-3.5', isFavorited && 'fill-current')} />
              {favLoading ? <Loader2 className="size-3 animate-spin" /> : null}
            </button>
          )}
          {(!launchId || !isOutlier) && (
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

const LIMIT = 80

export function VideosEmAlta() {
  useLocale()
  const searchParams = useSearchParams()
  const nicheFromUrl = searchParams.get('niche') ?? ''
  const launchIdFromUrl = searchParams.get('launch_id') ?? ''

  const [videos, setVideos] = useState<ScrapedVideoItem[]>([])
  const [filters, setFilters] = useState<{ countries: string[]; sources: string[] }>({ countries: [], sources: [] })
  const [niches, setNiches] = useState<{ source: string; is_subniche: boolean }[]>([])
  const [subniches, setSubniches] = useState<{ source: string; parent_niche: string }[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [country, setCountry] = useState<string>('')
  const [niche, setNiche] = useState<string>('')
  const [subniche, setSubniche] = useState<string>('')
  const [searchInput, setSearchInput] = useState<string>('')
  const [appliedSearch, setAppliedSearch] = useState<string>('')
  const [sort, setSort] = useState<'recent' | 'title'>('recent')

  useEffect(() => {
    if (nicheFromUrl) setNiche(nicheFromUrl)
  }, [nicheFromUrl])

  useEffect(() => {
    // Limpar subnicho quando o nicho mudar
    setSubniche('')
  }, [niche])

  useEffect(() => {
    getScrapedVideosFilters()
      .then(setFilters)
      .catch(() => setFilters({ countries: [], sources: [] }))
    
    // Carregar nichos e subnichos separadamente
    Promise.all([
      getScrapedNiches(),
      getScrapedSubniches()
    ])
      .then(([nichesData, subnichesData]) => {
        setNiches(nichesData)
        setSubniches(subnichesData)
      })
      .catch(() => {
        setNiches([])
        setSubniches([])
      })
  }, [])

  useEffect(() => {
    setLoading(true)
    getScrapedVideos(LIMIT, {
      country: country || undefined,
      niche: niche || undefined,
      subniche: subniche || undefined,
      search: appliedSearch || undefined,
      sort,
      launch_id: launchIdFromUrl || undefined,
    })
      .then(setVideos)
      .catch((e) => setError(e instanceof Error ? e.message : t('common.error', 'Erro')))
      .finally(() => setLoading(false))
  }, [country, niche, subniche, appliedSearch, sort, launchIdFromUrl])

  const refreshVideos = () => {
    if (!launchIdFromUrl) return
    setLoading(true)
    getScrapedVideos(LIMIT, {
      country: country || undefined,
      niche: niche || undefined,
      subniche: subniche || undefined,
      search: appliedSearch || undefined,
      sort,
      launch_id: launchIdFromUrl || undefined,
    })
      .then(setVideos)
      .finally(() => setLoading(false))
  }

  const uniqueVideos = useMemo(() => {
    const seen = new Set<string>()
    return videos.filter((v) => {
      if (seen.has(v.video_id)) return false
      seen.add(v.video_id)
      return true
    })
  }, [videos])

  const hasActiveFilters = !!(country || niche || subniche || appliedSearch || sort !== 'recent')

  const clearFilters = () => {
    setCountry('')
    setNiche('')
    setSubniche('')
    setSearchInput('')
    setAppliedSearch('')
    setSort('recent')
  }

  const showFilters = (
    <div className="mb-6 rounded-lg border border-border bg-muted/30 p-4">
      <span className="block text-sm font-medium text-foreground mb-4">{t('pages.videos.filtersLabel', 'Filtros:')}</span>
      
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 items-end">
        <div className="flex flex-col gap-1.5">
          <span className="text-sm text-muted-foreground">{t('pages.videos.countryLabel', 'País')}</span>
          <select
            value={country}
            onChange={(e) => setCountry(e.target.value)}
            disabled={loading}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
          >
            <option value="">{t('pages.videos.allOption', 'Todos')}</option>
            {filters.countries.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
        
        <div className="flex flex-col gap-1.5">
          <span className="text-sm text-muted-foreground">{t('pages.videos.nicheLabelFilter', 'Nicho')}</span>
          <select
            value={niche}
            onChange={(e) => setNiche(e.target.value)}
            disabled={loading}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
          >
            <option value="">{t('pages.videos.allOption', 'Todos')}</option>
            {niches.filter(n => !n.is_subniche).map((n) => (
              <option key={n.source} value={n.source}>{n.source}</option>
            ))}
          </select>
        </div>
        
        <div className="flex flex-col gap-1.5">
          <span className="text-sm text-muted-foreground">{t('pages.videos.subnicheLabel', 'Subnicho')}</span>
          <select
            value={subniche}
            onChange={(e) => setSubniche(e.target.value)}
            disabled={loading || !niche}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
          >
            <option value="">{t('pages.videos.allOption', 'Todos')}</option>
            {niche && subniches
              .filter((s) => s.parent_niche === niche)
              .map((s) => {
                // Remove o prefixo do nicho pai, mostrando apenas o nome do subnicho
                const displayName = s.source.replace(`${niche} › `, '')
                return (
                  <option key={s.source} value={s.source}>{displayName}</option>
                )
              })}
          </select>
        </div>
        
        <div className="flex flex-col gap-1.5">
          <span className="text-sm text-muted-foreground">{t('pages.videos.searchLabel', 'Buscar')}</span>
          <input
            type="text"
            placeholder={t('pages.videos.searchPlaceholder', 'Título ou canal')}
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && setAppliedSearch(searchInput.trim())}
            disabled={loading}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
          />
        </div>
        
        <div className="flex flex-col gap-1.5">
          <span className="text-sm text-muted-foreground">&nbsp;</span>
          <button
            type="button"
            onClick={async () => {
              const q = searchInput.trim()
              setAppliedSearch(q)
              if (q && launchIdFromUrl) {
                try {
                  await incrementValidationSearch(launchIdFromUrl)
                } catch {
                  // ignore
                }
              }
            }}
            disabled={loading}
            className="w-full rounded-md bg-brand px-2 py-1.5 text-sm font-medium text-white hover:bg-brand/90 disabled:opacity-60"
          >
            {t('pages.videos.searchLabel', 'Buscar')}
          </button>
        </div>
        
        <div className="flex flex-col gap-1.5">
          <span className="text-sm text-muted-foreground">{t('pages.videos.sortLabel', 'Ordenar')}</span>
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value as 'recent' | 'title')}
            disabled={loading}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
          >
            <option value="recent">{t('pages.videos.sortRecent', 'Recentes')}</option>
            <option value="title">{t('pages.videos.sortTitle', 'Título A-Z')}</option>
          </select>
        </div>
        
        <div className="flex flex-col gap-1.5">
          <span className="text-sm text-muted-foreground">&nbsp;</span>
          {hasActiveFilters ? (
            <button
              type="button"
              onClick={clearFilters}
              className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground hover:bg-surface-overlay focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
            >
              {t('pages.videos.clearFilters', 'Limpar filtros')}
            </button>
          ) : null}
        </div>
      </div>
    </div>
  )

  if (loading && videos.length === 0) {
    return (
      <section className="rounded-xl border border-border bg-surface-raised p-6">
        <h2 className="mb-2 flex items-center gap-2 text-base font-semibold text-foreground">
          <Flame className="size-5 text-amber-500" />
          {t('pages.videos.sectionTitle', 'Vídeos em alta — por país e nicho')}
        </h2>
        <p className="mb-4 text-sm text-muted-foreground">
          {t('pages.videos.sectionSubtitle', 'Vídeos em destaque raspados do YouTube. Use os filtros por país e nicho/subnicho.')}
        </p>
        {showFilters}
        <div className="flex items-center justify-center gap-2 py-12">
          <Loader2 className="size-6 animate-spin text-muted-foreground" />
          <span className="text-sm text-muted-foreground">{t('pages.videos.loadingVideos', 'Carregando vídeos...')}</span>
        </div>
      </section>
    )
  }

  if (error) {
    return (
      <section className="rounded-xl border border-border bg-surface-raised p-6">
        <h2 className="mb-2 flex items-center gap-2 text-base font-semibold text-foreground">
          <Flame className="size-5 text-amber-500" />
          {t('pages.videos.sectionTitle', 'Vídeos em alta — por país e nicho')}
        </h2>
        {showFilters}
        <p className="text-sm text-destructive">{error}</p>
      </section>
    )
  }

  if (uniqueVideos.length === 0) {
    return (
      <section className="rounded-xl border border-border bg-surface-raised p-6">
        <h2 className="mb-2 flex items-center gap-2 text-base font-semibold text-foreground">
          <Flame className="size-5 text-amber-500" />
          {t('pages.videos.sectionTitle', 'Vídeos em alta — por país e nicho')}
        </h2>
        <p className="mb-2 text-sm text-muted-foreground">
          {t('pages.videos.sectionSubtitle', 'Vídeos em destaque raspados do YouTube. Use os filtros por país e nicho/subnicho.')}
        </p>
        {showFilters}
        <p className="text-sm text-muted-foreground">
          {hasActiveFilters
            ? t('pages.videos.noVideosForFilters', 'Nenhum vídeo para os filtros selecionados. Tente outro país, nicho ou busca.')
            : t('pages.videos.noVideosScrapedYet', 'Nenhum vídeo raspado ainda. Um admin pode executar o scraper em Admin → Scrapers para popular esta seção.')}
        </p>
      </section>
    )
  }

  return (
    <section className="rounded-xl border border-border bg-surface-raised p-6">
      <h2 className="mb-2 flex items-center gap-2 text-base font-semibold text-foreground">
        <Flame className="size-5 text-amber-500" />
        {t('pages.videos.sectionTitle', 'Vídeos em alta — por país e nicho')}
      </h2>
      <p className="mb-2 text-sm text-muted-foreground">
        {t('pages.videos.sectionSubtitleWatch', 'Vídeos em destaque raspados do YouTube. Filtre por país e nicho/subnicho e clique para assistir.')}
      </p>
      {showFilters}
      <p className="mb-2 text-sm text-muted-foreground">
        {t('pages.videos.scrapedCount', '{{count}} vídeo(s) raspado(s)').replace('{{count}}', String(uniqueVideos.length))}
      </p>
      {loading && (
        <div className="mb-3 flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="size-4 animate-spin" />
          {t('pages.videos.updating', 'Atualizando…')}
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {uniqueVideos.map((v) => (
          <VideoCard
            key={v.video_id}
            v={v}
            launchId={launchIdFromUrl || undefined}
            onFavoriteChange={launchIdFromUrl ? refreshVideos : undefined}
          />
        ))}
      </div>
    </section>
  )
}