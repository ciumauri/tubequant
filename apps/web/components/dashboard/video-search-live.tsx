'use client'

import { useState, useEffect } from 'react'
import { useSearchParams } from 'next/navigation'
import { Link } from '@/components/link'
import { ExternalLink, Globe, Loader2, Search, Sparkles, Star, X } from 'lucide-react'
import { Switch } from '@/components/ui/switch'
import { searchVideosLive, type ScrapedVideoItem, type SearchVideosLiveResponse } from '@/lib/api/dashboard'
import { getOutlierFavorites, incrementValidationSearch, listLaunches, toggleOutlierFavorite, type OutlierFavoriteItem, type LaunchListItem } from '@/lib/api/starter'
import { cn } from '@/lib/utils'
import { LaunchSelector } from '@/components/dashboard/launch-selector'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { YOUTUBE_REGION_ISO_CODES } from '@/lib/youtube-region-codes'
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage'
import { toast } from '@/lib/utils/toast'

const YOUTUBE_WATCH = 'https://www.youtube.com/watch?v='
const DEFAULT_THUMB = (videoId: string) => `https://img.youtube.com/vi/${videoId}/mqdefault.jpg`

function liveSearchRegionCode(globalMode: boolean, country: string): string {
  if (globalMode) return 'US'
  const c = (country || 'BR').trim().toUpperCase().slice(0, 2)
  return c.length === 2 && /^[A-Z]{2}$/.test(c) ? c : 'BR'
}

function toastDiscoveryIndexWrite(res: SearchVideosLiveResponse, opts?: { short?: boolean }) {
  const c = res.discovery_index_candidates
  if (c === undefined || c === null) return
  if (res.discovery_index_write_ok === false) {
    toast.error(
      t('pages.videos.discoveryIndexWriteFailedTitle', 'Índice global'),
      {
        description:
          (res.discovery_index_write_error && res.discovery_index_write_error.trim()) ||
          t('pages.videos.discoveryIndexWriteFailedDesc', 'Falha ao gravar no cache. Veja os logs da API.'),
      },
    )
    return
  }
  toast.success(
    t(
      'pages.videos.discoveryIndexWriteOk',
      '{{n}} vídeos desta busca foram gravados ou atualizados no índice global. O total no banco só aumenta com vídeos novos; repetidos só atualizam.',
    ).replace('{{n}}', String(c)),
    { duration: opts?.short ? 4500 : 7000 },
  )
}

function formatSubCount(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2).replace(/\.?0+$/, '')}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(2).replace(/\.?0+$/, '')}K`
  return String(n)
}

function VideoCard({
  v,
  launchId,
  onFavoriteToggle,
}: {
  v: ScrapedVideoItem
  launchId?: string
  onFavoriteToggle?: (item: OutlierFavoriteItem, nowFavorited: boolean) => void
}) {
  const [favLoading, setFavLoading] = useState(false)
  const [isFavorited, setIsFavorited] = useState(v.is_favorited ?? false)
  const title = (v.title || t('pages.videos.noTitle', 'Sem título')).slice(0, 70)
  const channel = (v.channel_title || '—').slice(0, 40)
  const views = v.view_count_text || '—'
  const thumb = v.thumbnail_url || DEFAULT_THUMB(v.video_id)
  const magicScore = v.magic_score ?? null
  const publishedText = v.published_time_text ?? null
  const subCount = v.channel_sub_count != null ? formatSubCount(v.channel_sub_count) : null
  const ratio = v.outlier_ratio ?? (v.view_count != null && v.channel_sub_count != null && v.channel_sub_count > 0 ? v.view_count / v.channel_sub_count : null)
  const outlierBadge =
    ratio == null
      ? null
      : ratio >= 20
        ? { label: t('pages.videos.superOutlier', 'SUPER OUTLIER'), className: 'bg-violet-500/95 text-white shadow-[0_0_12px_rgba(139,92,246,0.6)]' }
        : ratio >= 10
          ? { label: t('pages.videos.outlier10x', 'OUTLIER 10x+'), className: 'bg-amber-500/90 text-white' }
          : ratio >= 5
            ? { label: t('pages.videos.potencial', 'POTENCIAL'), className: 'bg-emerald-500/90 text-white' }
            : null
  const isOutlier = (v.is_outlier ?? false) || (ratio != null && ratio >= 5)

  const handleFavoriteClick = async (e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    if (!launchId || favLoading) return
    setFavLoading(true)
    try {
      const res = await toggleOutlierFavorite(launchId, v.video_id, {
        title: v.title,
        thumbnail_url: v.thumbnail_url,
        channel_title: v.channel_title,
        view_count_text: v.view_count_text,
        published_time_text: v.published_time_text,
      })
      setIsFavorited(res.is_favorited)
      onFavoriteToggle?.(
        { video_id: v.video_id, title: v.title ?? null, thumbnail_url: v.thumbnail_url ?? null, channel_title: v.channel_title ?? null, view_count_text: v.view_count_text ?? null, published_time_text: v.published_time_text ?? null },
        res.is_favorited,
      )
    } finally {
      setFavLoading(false)
    }
  }

  const ModelarIcon = Sparkles
  return (
    <div className="card-neon group flex flex-col overflow-hidden rounded-xl border bg-surface-raised transition-colors hover:border-brand/40 hover:bg-surface-raised/80">
      <a
        href={`${YOUTUBE_WATCH}${v.video_id}`}
        target="_blank"
        rel="noopener noreferrer"
        className="flex flex-col flex-1 min-h-0"
      >
        <div className="relative aspect-video w-full shrink-0 bg-muted">
          <img src={thumb} alt="" className="h-full w-full object-cover" />
          {outlierBadge && (
            <span
              className={cn('absolute left-2 top-2 flex items-center gap-0.5 rounded px-1.5 py-0.5 text-xs font-medium', outlierBadge.className)}
              title={t('pages.videos.outlierBadgeHint', 'Views / inscritos do canal')}
            >
              {outlierBadge.label}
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
          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
            <span className="text-xs text-foreground-subtle">{views}</span>
            {publishedText && (
              <span className="text-xs text-muted-foreground">• {publishedText}</span>
            )}
          </div>
          {subCount && (
            <p className="mt-0.5 text-xs text-muted-foreground">
              {subCount} {t('pages.videos.subscribers', 'inscritos')}
            </p>
          )}
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            {magicScore != null && (
              <span
                className="rounded bg-brand/20 px-2 py-0.5 text-xs font-medium text-brand"
                title={t('pages.videos.magicScoreHint', 'Magic Score: potencial da keyword (0-100)')}
              >
                Magic Score - {magicScore}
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
      {outlierBadge && launchId && (
        <div className="border-t border-border px-3 py-2">
          <Link
            href={`/dashboard/my-launch?reference_video_id=${v.video_id}&reference_video_title=${encodeURIComponent(v.title ?? '')}`}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-brand/15 px-3 py-1.5 text-xs font-medium text-brand hover:bg-brand/25"
          >
            <ModelarIcon className="size-3.5" />
            {t('pages.videos.modelarEsteSucesso', 'Modelar este Sucesso')}
          </Link>
        </div>
      )}
    </div>
  )
}

export function VideoSearchLive({
  initialQuery = '',
  initialCountry,
  initialGlobalMode = false,
  initialOutliersOnly = false,
}: {
  initialQuery?: string
  initialCountry?: string
  initialGlobalMode?: boolean
  initialOutliersOnly?: boolean
} = {}) {
  useLocale()
  const searchParams = useSearchParams()
  const launchIdFromUrl = searchParams.get('launch_id') ?? ''

  const [launchId, setLaunchId] = useState(launchIdFromUrl)

  const [savedVideos, setSavedVideos] = useState<OutlierFavoriteItem[]>([])

  // Se não veio launch_id pela URL, busca o lançamento ativo automaticamente
  useEffect(() => {
    if (launchIdFromUrl) {
      setLaunchId(launchIdFromUrl)
      return
    }
    listLaunches()
      .then((res) => { if (res.active_launch_id) setLaunchId(res.active_launch_id) })
      .catch(() => {})
  }, [launchIdFromUrl])

  // Carrega vídeos salvos ao resolver o launchId
  useEffect(() => {
    if (!launchId) return
    getOutlierFavorites(launchId)
      .then((items) => setSavedVideos(items))
      .catch(() => {})
  }, [launchId])

  const handleFavoriteToggle = (item: OutlierFavoriteItem, nowFavorited: boolean) => {
    setSavedVideos((prev) => {
      if (nowFavorited) {
        if (prev.some((v) => v.video_id === item.video_id)) return prev
        return [item, ...prev]
      }
      return prev.filter((v) => v.video_id !== item.video_id)
    })
  }

  const handleRemoveSavedVideo = async (videoId: string) => {
    if (!launchId) return
    try {
      await toggleOutlierFavorite(launchId, videoId)
      setSavedVideos((prev) => prev.filter((v) => v.video_id !== videoId))
    } catch { /* silencioso */ }
  }

  const handleLaunchSelect = (launch: LaunchListItem) => {
    setLaunchId(launch.id)
    setSavedVideos([])
    setVideos([])
    getOutlierFavorites(launch.id)
      .then((items) => setSavedVideos(items))
      .catch(() => {})
  }

  const [searchInput, setSearchInput] = useState(initialQuery)
  const [appliedQuery, setAppliedQuery] = useState('')
  const [videos, setVideos] = useState<ScrapedVideoItem[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [country, setCountry] = useState(initialCountry ?? 'BR')
  const [globalMode, setGlobalMode] = useState(initialGlobalMode)
  const [outliersOnly, setOutliersOnly] = useState(initialOutliersOnly)

  // Restaurar última pesquisa do Explorador de Vídeos (quando não veio pela URL)
  useEffect(() => {
    if (initialQuery?.trim()) return
    const saved = getLastSearch<{ query?: string; country?: string; globalMode?: boolean; outliersOnly?: boolean }>('video_explorer')
    if (saved?.query) setSearchInput(saved.query)
    if (saved?.country) setCountry(saved.country)
    if (saved?.globalMode != null) setGlobalMode(saved.globalMode)
    if (saved?.outliersOnly != null) setOutliersOnly(saved.outliersOnly)
  }, [])

  useEffect(() => {
    if (initialQuery) setSearchInput(initialQuery)
  }, [initialQuery])
  useEffect(() => {
    if (initialCountry) setCountry(initialCountry)
  }, [initialCountry])
  useEffect(() => {
    setGlobalMode(initialGlobalMode)
  }, [initialGlobalMode])
  useEffect(() => {
    setOutliersOnly(initialOutliersOnly)
  }, [initialOutliersOnly])

  const [nextToken, setNextToken] = useState<string | null>(null)
  const [loadingMore, setLoadingMore] = useState(false)

  // Filtros enviados na busca
  const [filterType, setFilterType] = useState<'all' | 'videos' | 'shorts'>('all')
  const [sortBy, setSortBy] = useState<string>('relevance')
  const [dateRange, setDateRange] = useState<string>('')
  const [viewsRange, setViewsRange] = useState<string>('')
  const [channelSize, setChannelSize] = useState<string>('')

  const VIEWS_RANGE_MAP: Record<string, { min?: number; max?: number }> = {
    '0-10k':    { max: 10_000 },
    '10k-100k': { min: 10_000, max: 100_000 },
    '100k-1m':  { min: 100_000, max: 1_000_000 },
    '1m+':      { min: 1_000_000 },
  }

  const getFilterOpts = (overrides?: { filterType?: string; sortBy?: string; dateRange?: string; viewsRange?: string; channelSize?: string; outliersOnly?: boolean }) => {
    const ft = (overrides?.filterType ?? filterType) as 'all' | 'videos' | 'shorts'
    const vr = VIEWS_RANGE_MAP[overrides?.viewsRange ?? viewsRange] ?? {}
    const outOnly = overrides?.outliersOnly ?? outliersOnly
    return {
      search_type: ft !== 'all' ? ft : undefined,
      min_views: vr.min,
      max_views: vr.max,
      date_range: (overrides?.dateRange ?? dateRange) || undefined,
      sort_by: (overrides?.sortBy ?? sortBy) !== 'relevance' ? (overrides?.sortBy ?? sortBy) : undefined,
      channel_size: (overrides?.channelSize ?? channelSize) || undefined,
      outliers_only: outOnly || undefined,
    }
  }

  // Re-busca automaticamente quando qualquer filtro muda (só se já há uma query aplicada)
  const triggerSearchWithFilters = async (overrides: Parameters<typeof getFilterOpts>[0]) => {
    const q = appliedQuery.trim()
    if (!q) return
    setLoading(true)
    setError(null)
    setNextToken(null)
    try {
      const res = await searchVideosLive(q, {
        country: liveSearchRegionCode(globalMode, country),
        limit: 50,
        launch_id: launchId || undefined,
        global_mode: globalMode,
        ...getFilterOpts(overrides),
      })
      setVideos(res.videos)
      setNextToken(res.next_token)
      toastDiscoveryIndexWrite(res)
    } catch (e) {
      setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
      setVideos([])
      setNextToken(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (!initialQuery?.trim()) return
    setSearchInput(initialQuery)
    setAppliedQuery(initialQuery)
    setLoading(true)
    setError(null)
    setNextToken(null)
    searchVideosLive(initialQuery.trim(), {
      country: liveSearchRegionCode(globalMode, country),
      limit: 50,
      launch_id: launchId || undefined,
      global_mode: globalMode,
      ...getFilterOpts(),
    })
      .then((res) => {
        setVideos(res.videos)
        setNextToken(res.next_token)
        toastDiscoveryIndexWrite(res)
        if (launchId) incrementValidationSearch(launchId).catch(() => {})
      })
      .catch((e) => {
        setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
        setVideos([])
        setNextToken(null)
      })
      .finally(() => setLoading(false))
  }, [initialQuery, country, launchId, globalMode])

  const handleSearch = async () => {
    const q = searchInput.trim()
    if (!q) return
    setLastSearch('video_explorer', {
      query: q,
      country,
      globalMode,
      outliersOnly,
    })
    setAppliedQuery(q)
    setLoading(true)
    setError(null)
    setNextToken(null)
    try {
      const res = await searchVideosLive(q, {
        country: liveSearchRegionCode(globalMode, country),
        limit: 50,
        launch_id: launchId || undefined,
        global_mode: globalMode,
        ...getFilterOpts(),
      })
      setVideos(res.videos)
      setNextToken(res.next_token)
      toastDiscoveryIndexWrite(res)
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
        country: liveSearchRegionCode(globalMode, country),
        limit: 50,
        launch_id: launchId || undefined,
        global_mode: globalMode,
        continuation: nextToken,
        ...getFilterOpts(),
      })
      setVideos((prev) => {
        const seen = new Set(prev.map((v) => v.video_id))
        const newOnes = res.videos.filter((v) => !seen.has(v.video_id))
        return [...prev, ...newOnes]
      })
      setNextToken(res.next_token)
      toastDiscoveryIndexWrite(res, { short: true })
    } catch (e) {
      setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
    } finally {
      setLoadingMore(false)
    }
  }


  return (
    <div className="min-w-0 space-y-4">
      {/* Filtros */}
      <div className="card-neon rounded-lg border bg-muted/30 p-4 sm:p-5">
        <p className="mb-3 text-sm font-medium text-foreground">
          {t('pages.videos.filters', 'Filtros')}
        </p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {/* Tipo */}
          <div className="min-w-0 space-y-1.5">
            <label className="block text-xs font-medium text-foreground-subtle">{t('pages.videos.filterType', 'Tipo')}</label>
            <select
              value={filterType}
              onChange={(e) => {
                const v = e.target.value as 'all' | 'videos' | 'shorts'
                setFilterType(v)
                triggerSearchWithFilters({ filterType: v })
              }}
              disabled={loading}
              className="w-full min-w-0 rounded-lg border border-border bg-surface px-2 py-2 text-sm"
            >
              <option value="all">{t('pages.videos.filterAll', 'Todos')}</option>
              <option value="videos">{t('pages.videos.filterVideos', 'Só vídeos')}</option>
              <option value="shorts">{t('pages.videos.filterShorts', 'Só Shorts')}</option>
            </select>
          </div>
          {/* Ordenar por */}
          <div className="min-w-0 space-y-1.5">
            <label className="block text-xs font-medium text-foreground-subtle">{t('pages.videos.sortBy', 'Ordenar por')}</label>
            <select
              value={sortBy}
              onChange={(e) => {
                const v = e.target.value
                setSortBy(v)
                triggerSearchWithFilters({ sortBy: v })
              }}
              disabled={loading}
              className="w-full min-w-0 rounded-lg border border-border bg-surface px-2 py-2 text-sm"
            >
              <option value="relevance">{t('pages.videos.sortRelevance', 'Relevância')}</option>
              <option value="outlier">{t('pages.videos.sortOutlier', 'Maior Explosão (Outliers)')}</option>
              <option value="views">{t('pages.videos.sortViews', 'Visualizações')}</option>
              <option value="upload_date">{t('pages.videos.sortUploadDate', 'Data upload')}</option>
              <option value="rating">{t('pages.videos.sortRating', 'Avaliação')}</option>
            </select>
          </div>
          {/* Data de upload */}
          <div className="min-w-0 space-y-1.5">
            <label className="block text-xs font-medium text-foreground-subtle">{t('pages.videos.dateRange', 'Período')}</label>
            <select
              value={dateRange}
              onChange={(e) => {
                const v = e.target.value
                setDateRange(v)
                triggerSearchWithFilters({ dateRange: v })
              }}
              disabled={loading}
              className="w-full min-w-0 rounded-lg border border-border bg-surface px-2 py-2 text-sm"
            >
              <option value="">{t('pages.videos.dateAny', 'Qualquer data')}</option>
              <option value="last_hour">{t('pages.videos.dateLastHour', 'Última hora')}</option>
              <option value="today">{t('pages.videos.dateToday', 'Hoje')}</option>
              <option value="this_week">{t('pages.videos.dateThisWeek', 'Esta semana')}</option>
              <option value="this_month">{t('pages.videos.dateThisMonth', 'Este mês')}</option>
              <option value="this_year">{t('pages.videos.dateThisYear', 'Este ano')}</option>
            </select>
          </div>
          {/* Views Range */}
          <div className="min-w-0 space-y-1.5">
            <label className="block text-xs font-medium text-foreground-subtle">{t('pages.videos.viewsRange', 'Faixa de views')}</label>
            <select
              value={viewsRange}
              onChange={(e) => {
                const v = e.target.value
                setViewsRange(v)
                triggerSearchWithFilters({ viewsRange: v })
              }}
              disabled={loading}
              className="w-full min-w-0 rounded-lg border border-border bg-surface px-2 py-2 text-sm"
            >
              <option value="">{t('pages.videos.viewsAny', 'Qualquer')}</option>
              <option value="0-10k">0 – 10K</option>
              <option value="10k-100k">10K – 100K</option>
              <option value="100k-1m">100K – 1M</option>
              <option value="1m+">1M+</option>
            </select>
          </div>
          {/* Channel Size */}
          <div className="min-w-0 space-y-1.5 col-span-2 sm:col-span-1">
            <label className="block text-xs font-medium text-foreground-subtle">{t('pages.videos.channelSize', 'Tamanho do canal')}</label>
            <select
              value={channelSize}
              onChange={(e) => {
                const v = e.target.value
                setChannelSize(v)
                triggerSearchWithFilters({ channelSize: v })
              }}
              disabled={loading}
              className="w-full min-w-0 rounded-lg border border-border bg-surface px-2 py-2 text-sm"
            >
              <option value="">{t('pages.videos.channelAny', 'Qualquer')}</option>
              <option value="0-10k">0 – 10K subs</option>
              <option value="10k-100k">10K – 100K subs</option>
              <option value="100k-1m">100K – 1M subs</option>
              <option value="1m+">1M+ subs</option>
            </select>
          </div>
          {/* Só Outliers (10x+) */}
          <div className="flex items-end gap-2">
            <label className="flex cursor-pointer items-center gap-2 py-2">
              <input
                type="checkbox"
                checked={outliersOnly}
                onChange={(e) => {
                  setOutliersOnly(e.target.checked)
                  triggerSearchWithFilters({ outliersOnly: e.target.checked })
                }}
                disabled={loading}
                className="rounded border-border"
              />
              <span className="text-xs font-medium text-foreground-subtle">{t('pages.videos.outliersOnlyFilter', 'Só outliers (10x+ views/inscritos)')}</span>
            </label>
          </div>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">
          {t('pages.videos.filtersApplyOnSearch', 'Defina os filtros e clique em Buscar para aplicar.')}
          {' '}{t('pages.videos.channelSizeHint', 'Tamanho do canal requer YouTube API Key configurada.')}
        </p>
      </div>

      {/* Toggle Modo Global: OFF = Brasil, ON = EUA/UK, CPM em dólar */}
      <div className="card-neon flex flex-wrap items-center gap-3 rounded-lg border bg-muted/20 px-4 py-3">
        <Globe className="size-4 text-muted-foreground" />
        <span className="text-sm font-medium text-foreground">
          {t('pages.keywordAnalyzer.globalMode', 'Modo Global')}
        </span>
        <Switch
          checked={globalMode}
          onCheckedChange={setGlobalMode}
          aria-label={t('pages.keywordAnalyzer.globalModeAria', 'Modo Global: pesquisa EUA/UK e CPM em dólar')}
        />
        <span className="text-xs text-muted-foreground">
          {globalMode
            ? t('pages.keywordAnalyzer.globalModeOn', 'ON — Busca em inglês, EUA/UK · CPM estimado em dólar')
            : t('pages.keywordAnalyzer.globalModeOff', 'OFF — Pesquisa normal YouTube Brasil')}
        </span>
      </div>

      <div className="flex items-center justify-between gap-4">
        <p className="text-sm font-medium text-foreground">
          {t('pages.videos.searchVideos', 'Buscar vídeos')}
        </p>
        <LaunchSelector
          currentLaunchId={launchId}
          onSelect={handleLaunchSelect}
          className="shrink-0"
        />
      </div>

      <div className="flex min-w-0 flex-col gap-3 sm:flex-row sm:items-end">
        <div className="min-w-0 flex-1 space-y-1.5">
          <label htmlFor="live-search" className="sr-only">
            {t('pages.videos.searchVideos', 'Buscar vídeos')}
          </label>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 shrink-0 text-foreground-subtle" />
            <input
              id="live-search"
              type="text"
              placeholder={t('pages.niches.searchPlaceholderLive', 'Ex: investir com pouco dinheiro, review IA...')}
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              disabled={loading}
              className="w-full min-w-0 rounded-lg border border-border bg-surface px-3 py-2.5 pl-10 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
            />
          </div>
        </div>
        <div className="w-full space-y-1.5 sm:w-auto sm:min-w-20">
          <label htmlFor="live-country" className="block text-sm font-medium text-foreground">
            {t('pages.videos.countryLabel', 'País')}
          </label>
          <select
            id="live-country"
            value={country}
            onChange={(e) => setCountry(e.target.value)}
            disabled={loading || globalMode}
            className="w-full min-w-0 rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
          >
            {YOUTUBE_REGION_ISO_CODES.map((code) => (
              <option key={code} value={code}>
                {code} — {t(`regions.${code}`, code)}
              </option>
            ))}
          </select>
        </div>
        <button
          type="button"
          onClick={handleSearch}
          disabled={loading || !searchInput.trim()}
          className="flex w-full shrink-0 items-center justify-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-medium text-brand-foreground hover:bg-brand/90 disabled:opacity-60 sm:w-auto"
        >
          {loading ? <Loader2 className="size-4 animate-spin" /> : <Search className="size-4" />}
          {t('pages.videos.searchLabel', 'Buscar')}
        </button>
      </div>
      <p className="text-xs text-muted-foreground">
        {t(
          'pages.videos.explorerIndexHint',
          'Cada busca bem-sucedida pode gravar ou atualizar entradas no índice global de Descoberta → Outliers (visível para todos os usuários).',
        )}
      </p>

      {error && (
        <p className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive" role="alert">
          {error}
        </p>
      )}

      {loading && videos.length === 0 ? (
        <div className="flex items-center justify-center gap-2 py-12">
          <Loader2 className="size-6 animate-spin text-muted-foreground" />
          <span className="text-sm text-muted-foreground">{t('pages.niches.searchingYouTube', 'Buscando no YouTube...')}</span>
        </div>
      ) : appliedQuery && videos.length === 0 && !error ? (
        <p className="py-8 text-center text-sm text-foreground-subtle">
          {t('pages.niches.noResultsForQuery', 'Nenhum resultado para "{{query}}". Tente outro termo.').replace(
            '{{query}}',
            appliedQuery
          )}
        </p>
      ) : videos.length > 0 ? (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-sm text-foreground-subtle">
              {t('pages.videos.scrapedCount', '{{count}} vídeo(s) raspado(s)').replace('{{count}}', String(videos.length))}
            </p>
            {globalMode && (
              <span className="rounded bg-green-100 px-2 py-0.5 text-xs font-medium text-green-800 dark:bg-green-900/40 dark:text-green-200" title={t('pages.keywordAnalyzer.cpmUsdTooltip', 'CPM estimado mercado US/UK')}>
                {t('pages.videos.estimatedCpmUsd', 'CPM estimado (US/UK): ~$5–$30')}
              </span>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {videos.map((v) => (
                <VideoCard
                  key={v.video_id}
                  v={v}
                  launchId={launchId || undefined}
                  onFavoriteToggle={launchId ? handleFavoriteToggle : undefined}
                />
              ))}
          </div>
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

      {/* Seção Vídeos Salvos */}
      {launchId && savedVideos.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 sm:p-5">
          <div className="mb-3 flex items-center gap-2">
            <Star className="size-4 fill-amber-500 text-amber-500" />
            <h3 className="text-sm font-semibold text-foreground">
              {t('pages.videos.savedTitle', 'Vídeos Salvos')}
              <span className="ml-2 rounded-full bg-amber-500/20 px-2 py-0.5 text-xs text-amber-600">
                {savedVideos.length}
              </span>
            </h3>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {savedVideos.map((v) => {
              const thumb = v.thumbnail_url || DEFAULT_THUMB(v.video_id)
              const title = (v.title || '—').slice(0, 70)
              return (
                <div key={v.video_id} className="relative flex flex-col overflow-hidden rounded-xl border border-amber-500/20 bg-surface-raised">
                  <a
                    href={`${YOUTUBE_WATCH}${v.video_id}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex flex-col"
                  >
                    <div className="relative aspect-video w-full shrink-0 bg-muted">
                      <img src={thumb} alt="" className="h-full w-full object-cover" />
                    </div>
                    <div className="flex flex-1 flex-col p-3">
                      <p className="min-w-0 truncate text-sm font-medium text-foreground" title={v.title ?? undefined}>{title}</p>
                      <p className="mt-0.5 truncate text-xs text-foreground-subtle">{v.channel_title || '—'}</p>
                      <div className="mt-1 flex flex-wrap items-center gap-x-2">
                        <span className="text-xs text-foreground-subtle">{v.view_count_text || '—'}</span>
                        {v.published_time_text && (
                          <span className="text-xs text-muted-foreground">• {v.published_time_text}</span>
                        )}
                      </div>
                    </div>
                  </a>
                  <button
                    type="button"
                    onClick={() => handleRemoveSavedVideo(v.video_id)}
                    title={t('pages.videos.removeSaved', 'Remover dos salvos')}
                    className="absolute right-2 top-2 rounded-full bg-black/60 p-1 text-white transition-colors hover:bg-destructive"
                  >
                    <X className="size-3.5" />
                  </button>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
