'use client'

/**
 * Motor A: Keyword Analyzer (Demanda)
 * Fonte: YouTube Autocomplete Alphabet Soup
 * Score: posição no ranking × frequência entre queries
 */
import { useState, useEffect } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { Expand, Flame, Globe, Loader2, Play, Search, Star, TrendingUp, X } from 'lucide-react'
import { Switch } from '@/components/ui/switch'
import { suggestKeywords, getTrendingSeeds, type KeywordSuggestionItem } from '@/lib/api/dashboard'
import { incrementValidationSearch, toggleKeywordFavorite, getKeywordFavorites, listLaunches, type KeywordFavoriteItem, type LaunchListItem } from '@/lib/api/starter'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'
import { LaunchSelector } from '@/components/dashboard/launch-selector'
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage'

// Termos que consideramos alto CPM / destaque — só estes ganham destaque verde
const HIGH_CPM_TERMS_GLOBAL = [
  'passive income', 'make money online', 'side hustle', 'investing for beginners',
  'how to invest', 'make money from home',
]
const HIGH_CPM_TERMS_BR = [
  'finanças', 'investimentos', 'dinheiro', 'marketing', 'receita', 'negócios',
  'economia', 'carreira', 'empreendedorismo', 'renda', 'trabalho', 'curso',
]

function isAltoCpmTerm(term: string, list: readonly string[]): boolean {
  const lower = term.toLowerCase()
  return list.some((t) => lower.includes(t))
}

function KeywordRow({
  k,
  launchId,
  isFavorited,
  showCpmColumn,
  onToggle,
  onKeywordClick,
}: {
  k: KeywordSuggestionItem
  launchId?: string
  isFavorited?: boolean
  showCpmColumn?: boolean
  onToggle?: (keyword: string, nowFavorited: boolean, item?: KeywordSuggestionItem) => void
  onKeywordClick?: (keyword: string) => void
}) {
  const [loading, setLoading] = useState(false)

  const scoreColor =
    k.volume_score >= 70 ? 'text-green-500' :
    k.volume_score >= 40 ? 'text-amber-500' : 'text-muted-foreground'

  const handleFavorite = async () => {
    if (!launchId || loading) return
    setLoading(true)
    try {
      const res = await toggleKeywordFavorite(launchId, k.keyword, k.volume_score, k.trend, k.frequency, k.trends_score)
      onToggle?.(k.keyword, res.is_favorited, k)
    } finally {
      setLoading(false)
    }
  }

  const freq = k.frequency ?? 0
  const ts = k.trends_score ?? null

  const freqColor =
    freq >= 5 ? 'text-green-500' :
    freq >= 3 ? 'text-amber-500' :
    freq >= 2 ? 'text-foreground' : 'text-muted-foreground'

  const trendsColor =
    (ts ?? 0) >= 50 ? 'text-green-500' :
    (ts ?? 0) >= 20 ? 'text-amber-500' : 'text-foreground'

  return (
    <tr className="group border-b border-border transition-colors hover:bg-muted/30">
      <td className="px-4 py-3 text-sm text-foreground">
        {onKeywordClick ? (
          <button
            type="button"
            onClick={() => onKeywordClick(k.keyword)}
            className="text-left font-medium text-foreground underline-offset-2 hover:underline hover:text-brand"
            title={t('pages.keywordAnalyzer.goToVideos', 'Buscar vídeos com esta keyword')}
          >
            {k.keyword}
          </button>
        ) : (
          k.keyword
        )}
      </td>
      <td className="px-4 py-3 text-right">
        <span className={cn('text-sm font-semibold tabular-nums', scoreColor)}>{k.volume_score}</span>
      </td>
      <td className="px-4 py-3 text-right">
        {k.opportunity_score != null && k.opportunity_score !== k.volume_score ? (
          <span className="text-sm font-semibold tabular-nums text-amber-600 dark:text-amber-400" title={t('pages.keywordAnalyzer.colOpportunityTooltip', 'Bônus quando contém palavra de retenção (curiosidade/mistério)')}>
            {k.opportunity_score}
          </span>
        ) : (
          <span className="text-xs text-muted-foreground/60">—</span>
        )}
      </td>
      <td className="px-4 py-3 text-right">
        <span
          className={cn('text-sm font-semibold tabular-nums', freqColor)}
          title="Nº de variações do Alphabet Soup que retornaram esta keyword"
        >
          {freq > 0 ? `${freq}x` : '—'}
        </span>
      </td>
      {showCpmColumn && (
        <td className="px-4 py-3 text-right text-sm font-medium text-green-600 dark:text-green-400" title={t('pages.keywordAnalyzer.cpmUsdTooltip', 'CPM estimado mercado US/UK')}>
          {k.estimated_cpm_usd ?? '—'}
        </td>
      )}
      <td className="px-4 py-3 text-right">
        {ts != null && ts > 0 ? (
          <span
            className={cn('text-sm font-semibold tabular-nums', trendsColor)}
            title="Interesse relativo no YouTube via Google Trends (0-100)"
          >
            {ts}
          </span>
        ) : (
          <span className="text-xs text-muted-foreground/40">—</span>
        )}
      </td>
      <td className="px-4 py-3 text-center">
        <span
          className={cn(
            'inline-block rounded px-2 py-0.5 text-xs font-medium',
            k.trend === 'up' && 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
            k.trend === 'down' && 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400',
            (k.trend === 'stable' || !['up', 'down'].includes(k.trend)) && 'bg-muted text-muted-foreground'
          )}
        >
          {k.trend === 'up' ? '↑' : k.trend === 'down' ? '↓' : '→'}
        </span>
      </td>
      <td className="px-4 py-3">
        <div className="flex flex-wrap items-center justify-end gap-2">
          {onKeywordClick && (
            <button
              type="button"
              onClick={() => onKeywordClick(k.keyword)}
              title={t('pages.keywordAnalyzer.goToVideos', 'Buscar vídeos com esta keyword')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/15 px-2.5 py-1.5 text-xs font-medium text-brand transition-colors hover:bg-brand/25 hover:border-brand/60"
            >
              <Play className="size-3.5 shrink-0" aria-hidden />
              {t('pages.keywordAnalyzer.verVideos', 'Ver vídeos')}
            </button>
          )}
          {launchId && (
            <button
              type="button"
              onClick={handleFavorite}
              disabled={loading}
              title={isFavorited ? t('pages.keywordAnalyzer.unfavorite', 'Remover favorito') : t('pages.keywordAnalyzer.favorite', 'Salvar keyword')}
              className={cn(
                'inline-flex size-8 items-center justify-center rounded-lg border border-border bg-muted/30 transition-colors disabled:opacity-50 hover:bg-muted',
                isFavorited
                  ? 'border-amber-500/40 bg-amber-500/15 text-amber-500'
                  : 'text-muted-foreground hover:text-amber-500 hover:border-amber-500/30'
              )}
            >
              {loading ? (
                <Loader2 className="size-3.5 animate-spin" aria-hidden />
              ) : (
                <Star className={cn('size-3.5', isFavorited && 'fill-current')} aria-hidden />
              )}
            </button>
          )}
        </div>
      </td>
    </tr>
  )
}

export function KeywordAnalyzer() {
  useLocale()
  const searchParams = useSearchParams()
  const router = useRouter()
  const launchIdFromUrl = searchParams.get('launch_id') ?? ''

  const [launchId, setLaunchId] = useState(launchIdFromUrl)
  const [launches, setLaunches] = useState<LaunchListItem[]>([])
  const [seedInput, setSeedInput] = useState('')
  const [lastSeed, setLastSeed] = useState('')
  const [keywords, setKeywords] = useState<KeywordSuggestionItem[]>([])
  const [loading, setLoading] = useState(false)
  const [expanding, setExpanding] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [country, setCountry] = useState('BR')
  const [globalMode, setGlobalMode] = useState(false)
  const [savedKeywords, setSavedKeywords] = useState<KeywordFavoriteItem[]>([])
  const [isExpanded, setIsExpanded] = useState(false)
  const [trendingSeeds, setTrendingSeeds] = useState<{ brasil: string[]; global: string[] }>({ brasil: [], global: [] })

  const currentLaunch = launches.find((l) => l.id === launchId)
  const favoritedSet = new Set(savedKeywords.map((k) => k.keyword))

  // Carrega lista de lançamentos
  useEffect(() => {
    listLaunches()
      .then((res) => {
        setLaunches(res.launches.filter((l) => !l.is_archived))
        if (launchIdFromUrl) {
          setLaunchId(launchIdFromUrl)
        } else if (res.active_launch_id) {
          setLaunchId(res.active_launch_id)
        }
      })
      .catch(() => {})
  }, [launchIdFromUrl])

  // Tendências reais: Brasil e Global (YouTube Autocomplete). Nada mocado.
  useEffect(() => {
    getTrendingSeeds()
      .then((data) => setTrendingSeeds({ brasil: data.brasil || [], global: data.global || [] }))
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (!launchId) return
    getKeywordFavorites(launchId)
      .then((items) => setSavedKeywords(items))
      .catch(() => {})
  }, [launchId])

  // Restaurar última pesquisa e resultado (variações encontradas)
  useEffect(() => {
    const saved = getLastSearch<{
      seedInput?: string
      country?: string
      globalMode?: boolean
      lastSeed?: string
      keywords?: KeywordSuggestionItem[]
    }>('keyword_analyzer')
    if (saved?.seedInput) setSeedInput(saved.seedInput)
    if (saved?.country) setCountry(saved.country)
    if (saved?.globalMode != null) setGlobalMode(saved.globalMode)
    if (saved?.lastSeed) setLastSeed(saved.lastSeed)
    if (saved?.keywords && Array.isArray(saved.keywords) && saved.keywords.length > 0) {
      setKeywords(saved.keywords)
    }
  }, [])

  const runAnalysisWithSeed = async (seed: string) => {
    const s = seed.trim()
    if (!s || loading) return
    setLoading(true)
    setError(null)
    setKeywords([])
    setIsExpanded(false)
    try {
      const res = await suggestKeywords(s, {
        country: globalMode ? 'US' : country,
        max_suggestions: 30,
        launch_id: launchId || undefined,
        global_mode: globalMode,
      })
      setKeywords(res.keywords)
      setLastSeed(s)
      setLastSearch('keyword_analyzer', {
        seedInput: s,
        country,
        globalMode,
        lastSeed: s,
        keywords: res.keywords,
      })
      if (launchId) {
        incrementValidationSearch(launchId).catch(() => {})
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
    } finally {
      setLoading(false)
    }
  }

  const handleAnalyze = async () => {
    const seed = seedInput.trim()
    if (!seed || loading) return
    await runAnalysisWithSeed(seed)
  }

  const handleExpand = async () => {
    const seed = lastSeed || seedInput.trim()
    if (!seed || expanding) return
    setExpanding(true)
    try {
      const res = await suggestKeywords(seed, {
        country: globalMode ? 'US' : country,
        max_suggestions: 100,
        expand: true,
        launch_id: launchId || undefined,
        global_mode: globalMode,
      })
      setKeywords(res.keywords)
      setIsExpanded(true)
    } catch {
      // silencioso
    } finally {
      setExpanding(false)
    }
  }

  /** Navega para o Explorador de Vídeos com a keyword. */
  const handleKeywordClickGoToVideos = (keyword: string) => {
    const params = new URLSearchParams({ q: keyword, country: globalMode ? 'US' : country, global: globalMode ? '1' : '0' })
    if (launchId) params.append('launch_id', launchId)
    router.push(`/dashboard/video-explorer?${params.toString()}`)
  }

  // Quando resultados chegam, enriquece favoritos salvos que ainda não têm frequency/trends_score
  useEffect(() => {
    if (keywords.length === 0 || savedKeywords.length === 0) return
    const resultMap = new Map(keywords.map((k) => [k.keyword, k]))
    setSavedKeywords((prev) =>
      prev.map((saved) => {
        if (saved.frequency != null && saved.trends_score != null) return saved
        const match = resultMap.get(saved.keyword)
        if (!match) return saved
        return {
          ...saved,
          frequency: saved.frequency ?? match.frequency ?? null,
          trends_score: saved.trends_score ?? match.trends_score ?? null,
        }
      })
    )
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [keywords])

  const handleToggleFavorite = (keyword: string, nowFavorited: boolean, item?: KeywordSuggestionItem) => {
    setSavedKeywords((prev) => {
      if (nowFavorited && item) {
        if (prev.some((k) => k.keyword === keyword)) return prev
        return [{
          keyword,
          volume_score: item.volume_score,
          trend: item.trend ?? null,
          frequency: item.frequency ?? null,
          trends_score: item.trends_score ?? null,
        }, ...prev]
      }
      return prev.filter((k) => k.keyword !== keyword)
    })
  }

  const handleRemoveSaved = async (keyword: string) => {
    if (!launchId) return
    try {
      await toggleKeywordFavorite(launchId, keyword)
      setSavedKeywords((prev) => prev.filter((k) => k.keyword !== keyword))
    } catch {
      // silencioso
    }
  }

  const handleLaunchSelect = (launch: LaunchListItem) => {
    setLaunchId(launch.id)
    setSavedKeywords([])
    setKeywords([])
    setLastSeed('')
    setSeedInput('')
    getKeywordFavorites(launch.id)
      .then((items) => setSavedKeywords(items))
      .catch(() => {})
  }

  const avgScore = keywords.length > 0
    ? Math.round(keywords.reduce((s, k) => s + k.volume_score, 0) / keywords.length)
    : null

  return (
    <div className="min-w-0 space-y-6">
      <div className="card-neon rounded-xl border bg-surface-raised p-4 sm:p-6">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 className="mb-1 text-xl font-semibold text-foreground">
              {t('pages.keywordAnalyzer.title', 'Keyword Analyzer')}
            </h2>
            <p className="text-sm text-foreground-subtle">
              {t(
                'pages.keywordAnalyzer.subtitle',
                'Mede o interesse do público. Digite um termo-semente e veja variações long-tail com Search Volume Score (0-100).'
              )}
            </p>
          </div>
          <LaunchSelector
            currentLaunchId={launchId}
            onSelect={handleLaunchSelect}
            className="shrink-0"
          />
        </div>

        {/* Tendências reais: OFF = só Brasil, ON = só Global */}
        {!globalMode && trendingSeeds.brasil.length > 0 && (
          <div className="mb-3 rounded-lg border border-border bg-muted/30 p-3 dark:bg-muted/20">
            <p className="mb-1 text-xs font-medium text-foreground-subtle">
              {t('pages.keywordAnalyzer.trendingBrasil', 'Brasil — tendências reais')}
            </p>
            <p className="mb-2 flex items-center gap-1.5 text-xs text-muted-foreground">
              <Search className="size-3.5 shrink-0" aria-hidden />
              {t('pages.keywordAnalyzer.trendingClickHint', 'Clique em um termo para analisar a demanda')}
            </p>
            <div className="flex flex-wrap gap-2">
              {trendingSeeds.brasil.map((s) => {
                const destaque = isAltoCpmTerm(s, HIGH_CPM_TERMS_BR)
                return (
                  <button
                    key={`br-${s}`}
                    type="button"
                    onClick={() => {
                      setSeedInput(s)
                      runAnalysisWithSeed(s)
                    }}
                    className={cn(
                      'inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-sm font-medium transition',
                      destaque
                        ? 'border-emerald-500/60 bg-emerald-500/15 text-emerald-700 dark:border-emerald-400/50 dark:bg-emerald-500/20 dark:text-emerald-300'
                        : 'border-border bg-surface text-foreground hover:bg-muted hover:border-brand/40'
                    )}
                  >
                    <Search className="size-3.5 shrink-0 opacity-70" aria-hidden />
                    {s}
                  </button>
                )
              })}
            </div>
            <p className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground">
              <Flame className="size-3.5 shrink-0 text-amber-500 dark:text-amber-400" aria-hidden />
              {t('pages.keywordAnalyzer.trendingBrasilLegend', 'Verde = termos de alto CPM/destaque')}
            </p>
          </div>
        )}
        {globalMode && trendingSeeds.global.length > 0 && (
          <div className="mb-3 rounded-lg border border-border bg-muted/30 p-3 dark:bg-muted/20">
            <p className="mb-1 text-xs font-medium text-foreground-subtle">
              {t('pages.keywordAnalyzer.trendingGlobal', 'Global (EUA/UK) — tendências reais')}
            </p>
            <p className="mb-2 flex items-center gap-1.5 text-xs text-muted-foreground">
              <Search className="size-3.5 shrink-0" aria-hidden />
              {t('pages.keywordAnalyzer.trendingClickHint', 'Clique em um termo para analisar a demanda')}
            </p>
            <div className="flex flex-wrap gap-2">
              {trendingSeeds.global.map((s) => {
                const altoCpm = isAltoCpmTerm(s, HIGH_CPM_TERMS_GLOBAL)
                return (
                  <button
                    key={`us-${s}`}
                    type="button"
                    onClick={() => {
                      setSeedInput(s)
                      runAnalysisWithSeed(s)
                    }}
                    className={cn(
                      'inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-sm font-medium transition',
                      altoCpm
                        ? 'border-emerald-500/60 bg-emerald-500/15 text-emerald-700 dark:border-emerald-400/50 dark:bg-emerald-500/20 dark:text-emerald-300'
                        : 'border-border bg-surface text-foreground hover:bg-muted hover:border-brand/40'
                    )}
                  >
                    <Search className="size-3.5 shrink-0 opacity-70" aria-hidden />
                    {s}
                  </button>
                )
              })}
            </div>
            <p className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground">
              <Flame className="size-3.5 shrink-0 text-amber-500 dark:text-amber-400" aria-hidden />
              {t('pages.keywordAnalyzer.trendingGlobalLegend', 'Verde = termos de alto CPM (EUA)')}
            </p>
          </div>
        )}

        {/* Toggle Modo Global: OFF = Brasil, ON = traduz para EN, EUA/UK, CPM em dólar */}
        <div className="mb-4 flex flex-wrap items-center gap-3 rounded-lg border border-border bg-muted/20 px-4 py-3">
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

        <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
          <div className="min-w-0 flex-1 space-y-1.5">
            <label htmlFor="seed-keyword" className="block text-sm font-medium text-foreground">
              {t('pages.keywordAnalyzer.seedLabel', 'Termo-semente')}
            </label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 shrink-0 text-foreground-subtle" />
              <input
                id="seed-keyword"
                type="text"
                placeholder={t('pages.keywordAnalyzer.seedPlaceholder', 'Ex: Inteligência Artificial, Investimentos...')}
                value={seedInput}
                onChange={(e) => setSeedInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleAnalyze()}
                disabled={loading}
                className="w-full min-w-0 rounded-lg border border-border bg-surface px-3 py-2.5 pl-10 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
              />
            </div>
          </div>
          <div className="w-full space-y-1.5 sm:w-auto sm:min-w-24">
            <label htmlFor="keyword-country" className="block text-sm font-medium text-foreground">
              {t('pages.videos.countryLabel', 'País')}
            </label>
            <select
              id="keyword-country"
              value={country}
              onChange={(e) => setCountry(e.target.value)}
              disabled={loading}
              className="w-full min-w-0 rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
            >
              <option value="BR">BR</option>
              <option value="US">US</option>
              <option value="PT">PT</option>
              <option value="ES">ES</option>
            </select>
          </div>
          <button
            type="button"
            onClick={handleAnalyze}
            disabled={loading || !seedInput.trim()}
            className="flex w-full shrink-0 items-center justify-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-medium text-brand-foreground hover:bg-brand/90 disabled:opacity-60 sm:w-auto"
          >
            {loading ? <Loader2 className="size-4 animate-spin" /> : <TrendingUp className="size-4" />}
            {t('pages.keywordAnalyzer.analyzeButton', 'Analisar demanda')}
          </button>
          {lastSeed && !isExpanded && (
            <button
              type="button"
              onClick={handleExpand}
              disabled={expanding}
              title={t('pages.keywordAnalyzer.expandTooltip', 'Varre A-Z + intenções para encontrar 100+ variações')}
              className="flex w-full shrink-0 items-center justify-center gap-2 rounded-lg border border-border bg-surface px-4 py-2.5 text-sm font-medium text-foreground hover:bg-muted disabled:opacity-60 sm:w-auto"
            >
              {expanding ? <Loader2 className="size-4 animate-spin" /> : <Expand className="size-4" />}
              {expanding
                ? t('pages.keywordAnalyzer.expanding', 'Expandindo...')
                : t('pages.keywordAnalyzer.expandButton', 'Expandir Sugestões')}
            </button>
          )}
        </div>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      {loading && keywords.length === 0 ? (
        <div className="flex items-center justify-center gap-2 py-12">
          <Loader2 className="size-6 animate-spin text-muted-foreground" />
          <span className="text-sm text-muted-foreground">
            {t('pages.keywordAnalyzer.analyzing', 'Analisando demanda...')}
          </span>
        </div>
      ) : keywords.length > 0 ? (
        <div className="space-y-4">
          {avgScore != null && (
            <div className="rounded-lg border border-border bg-muted/30 p-4">
              <p className="text-sm font-medium text-foreground-subtle">
                {t('pages.keywordAnalyzer.audienceSummary', 'Resumo de público')}
              </p>
              <p className="mt-1 text-2xl font-bold text-foreground">
                {avgScore >= 50
                  ? t('pages.keywordAnalyzer.audienceGood', 'Tema com bom público')
                  : t('pages.keywordAnalyzer.audienceLow', 'Público moderado — considere nichos mais específicos')}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {t('pages.keywordAnalyzer.avgVolumeScore', 'Média Search Volume Score')}: {avgScore}/100
              </p>
            </div>
          )}
          <div className="card-neon overflow-hidden rounded-xl border">
            <div className="flex items-center justify-between border-b border-border bg-muted/40 px-4 py-3">
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-foreground">
                  {t('pages.keywordAnalyzer.resultsTitle', 'Variações encontradas')}
                </span>
                <span className="rounded-full bg-brand/10 px-2 py-0.5 text-xs font-medium text-brand">
                  {keywords.length}
                </span>
                {isExpanded && (
                  <span className="rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium text-green-700 dark:bg-green-900/30 dark:text-green-400">
                    {t('pages.keywordAnalyzer.expandedBadge', 'Expandido A-Z')}
                  </span>
                )}
              </div>
              {!isExpanded && lastSeed && (
                <button
                  type="button"
                  onClick={handleExpand}
                  disabled={expanding}
                  className="flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-muted-foreground hover:bg-muted hover:text-foreground disabled:opacity-50"
                >
                  {expanding ? <Loader2 className="size-3 animate-spin" /> : <Expand className="size-3" />}
                  {expanding
                    ? t('pages.keywordAnalyzer.expanding', 'Expandindo...')
                    : t('pages.keywordAnalyzer.expandButton', 'Expandir A-Z')}
                </button>
              )}
            </div>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border">
                  <th className="px-4 py-2.5 text-left text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                    {t('pages.keywordAnalyzer.colKeyword', 'Keyword')}
                  </th>
                  <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                    <span title={t('pages.keywordAnalyzer.colVolumeTooltip', 'Popularidade por autocomplete: posição × frequência (0-100)')}>
                      {t('pages.keywordAnalyzer.colVolume', 'Score')}
                    </span>
                  </th>
                  <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                    <span title={t('pages.keywordAnalyzer.colOpportunityTooltip', 'Bônus quando contém palavra de retenção (curiosidade/mistério)')}>
                      {t('pages.keywordAnalyzer.colOpportunity', 'Oportun.')}
                    </span>
                  </th>
                  <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                    <span title={t('pages.keywordAnalyzer.colFreqTooltip', 'Nº de variações do Alphabet Soup que retornaram esta keyword. Quanto maior, mais popular.')}>
                      {t('pages.keywordAnalyzer.colFreq', 'Freq.')}
                    </span>
                  </th>
                  {keywords.some((k) => k.estimated_cpm_usd) && (
                    <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                      {t('pages.keywordAnalyzer.colCpmUsd', 'CPM est. (USD)')}
                    </th>
                  )}
                  <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                    <span title={t('pages.keywordAnalyzer.colTrendsTooltip', 'Interesse relativo no YouTube via Google Trends (0-100). Top 30 resultados.')}>
                      {t('pages.keywordAnalyzer.colTrends', 'Trends')}
                    </span>
                  </th>
                  <th className="px-4 py-2.5 text-center text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                    {t('pages.keywordAnalyzer.colTrend', 'Tendência')}
                  </th>
                  <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                    {t('pages.keywordAnalyzer.colActions', 'Ações')}
                  </th>
                </tr>
              </thead>
              <tbody>
                {keywords.map((k) => (
                  <KeywordRow
                    key={k.keyword}
                    k={k}
                    launchId={launchId || undefined}
                    isFavorited={favoritedSet.has(k.keyword)}
                    showCpmColumn={keywords.some((x) => x.estimated_cpm_usd)}
                    onToggle={handleToggleFavorite}
                    onKeywordClick={handleKeywordClickGoToVideos}
                  />
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      {/* Seção de Keywords Salvas */}
      {launchId && savedKeywords.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-amber-500/30 bg-amber-500/5">
          <div className="flex items-center gap-2 border-b border-amber-500/20 px-4 py-3">
            <Star className="size-4 fill-amber-500 text-amber-500" />
            <h3 className="text-sm font-semibold text-foreground">
              {t('pages.keywordAnalyzer.savedTitle', 'Keywords Salvas')}
            </h3>
            <span className="rounded-full bg-amber-500/20 px-2 py-0.5 text-xs text-amber-600">
              {savedKeywords.length}
            </span>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-amber-500/10">
                <th className="px-4 py-2.5 text-left text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                  {t('pages.keywordAnalyzer.colKeyword', 'Keyword')}
                </th>
                <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                  {t('pages.keywordAnalyzer.colVolume', 'Magic Score')}
                </th>
                <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                  {t('pages.keywordAnalyzer.colFreq', 'Freq.')}
                </th>
                <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                  {t('pages.keywordAnalyzer.colTrends', 'Trends')}
                </th>
                <th className="px-4 py-2.5 text-center text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                  {t('pages.keywordAnalyzer.colTrend', 'Tendência')}
                </th>
                <th className="px-4 py-2.5 text-right text-xs font-medium uppercase tracking-wide text-foreground-subtle">
                  {t('pages.keywordAnalyzer.colActions', 'Ações')}
                </th>
              </tr>
            </thead>
            <tbody>
              {savedKeywords.map((k) => {
                const scoreColor =
                  (k.volume_score ?? 0) >= 70 ? 'text-green-500' :
                  (k.volume_score ?? 0) >= 40 ? 'text-amber-500' : 'text-muted-foreground'
                const freq = k.frequency ?? 0
                const ts = k.trends_score ?? null
                const freqColor = freq >= 5 ? 'text-green-500' : freq >= 3 ? 'text-amber-500' : freq >= 2 ? 'text-foreground' : 'text-muted-foreground'
                const trendsColor = (ts ?? 0) >= 50 ? 'text-green-500' : (ts ?? 0) >= 20 ? 'text-amber-500' : 'text-foreground'
                return (
                  <tr key={k.keyword} className="border-b border-amber-500/10 last:border-0 hover:bg-amber-500/5">
                    <td className="px-4 py-3 text-sm font-medium text-foreground">{k.keyword}</td>
                    <td className="px-4 py-3 text-right">
                      {k.volume_score != null
                        ? <span className={cn('text-sm font-semibold tabular-nums', scoreColor)}>{k.volume_score}</span>
                        : <span className="text-xs text-muted-foreground/40">—</span>}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className={cn('text-sm font-semibold tabular-nums', freqColor)}>
                        {freq > 0 ? `${freq}x` : '—'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {ts != null && ts > 0
                        ? <span className={cn('text-sm font-semibold tabular-nums', trendsColor)}>{ts}</span>
                        : <span className="text-xs text-muted-foreground/40">—</span>}
                    </td>
                    <td className="px-4 py-3 text-center">
                      {k.trend && (
                        <span className={cn(
                          'inline-block rounded px-2 py-0.5 text-xs font-medium',
                          k.trend === 'up' && 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
                          k.trend === 'down' && 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400',
                          (k.trend === 'stable' || !['up', 'down'].includes(k.trend)) && 'bg-muted text-muted-foreground'
                        )}>
                          {k.trend === 'up' ? '↑' : k.trend === 'down' ? '↓' : '→'}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => handleKeywordClickGoToVideos(k.keyword)}
                          title={t('pages.keywordAnalyzer.goToVideos', 'Buscar vídeos com esta keyword')}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/15 px-2.5 py-1.5 text-xs font-medium text-brand transition-colors hover:bg-brand/25 hover:border-brand/60"
                        >
                          <Play className="size-3.5 shrink-0" aria-hidden />
                          {t('pages.keywordAnalyzer.verVideos', 'Ver vídeos')}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleRemoveSaved(k.keyword)}
                          title={t('pages.keywordAnalyzer.unfavorite', 'Remover favorito')}
                          className="inline-flex size-8 items-center justify-center rounded-lg border border-border bg-muted/30 text-muted-foreground transition-colors hover:bg-destructive/10 hover:border-destructive/40 hover:text-destructive"
                        >
                          <X className="size-3.5" aria-hidden />
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
