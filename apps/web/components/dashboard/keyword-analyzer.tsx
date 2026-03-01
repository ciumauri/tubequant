'use client'

/**
 * Motor A: Keyword Analyzer (Demanda)
 *
 * Ferramenta separada do Explorador de Vídeos.
 * Mede o interesse do público: o que estão digitando na barra de busca?
 * Fonte: Google Trends (gprop=youtube) + Autocomplete do YouTube (fallback).
 */
import { useState, useEffect } from 'react'
import { useSearchParams } from 'next/navigation'
import { Loader2, Search, Star, TrendingUp, X } from 'lucide-react'
import { suggestKeywords, type KeywordSuggestionItem } from '@/lib/api/dashboard'
import { incrementValidationSearch, toggleKeywordFavorite, getKeywordFavorites, listLaunches, type KeywordFavoriteItem } from '@/lib/api/starter'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'

function KeywordCard({
  k,
  launchId,
  isFavorited,
  onToggle,
}: {
  k: KeywordSuggestionItem
  launchId?: string
  isFavorited?: boolean
  onToggle?: (keyword: string, nowFavorited: boolean, item?: KeywordSuggestionItem) => void
}) {
  const [loading, setLoading] = useState(false)

  const scoreColor =
    k.volume_score >= 70 ? 'text-green-600' : k.volume_score >= 40 ? 'text-amber-600' : 'text-muted-foreground'
  const trendLabel =
    k.trend === 'up'
      ? t('pages.keywordAnalyzer.trendUp', '↑')
      : k.trend === 'down'
        ? t('pages.keywordAnalyzer.trendDown', '↓')
        : k.trend === 'stable'
          ? t('pages.keywordAnalyzer.trendStable', '→')
          : k.trend

  const handleFavorite = async () => {
    if (!launchId || loading) return
    setLoading(true)
    try {
      const res = await toggleKeywordFavorite(launchId, k.keyword, k.volume_score, k.trend)
      onToggle?.(k.keyword, res.is_favorited, k)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex items-center justify-between rounded-lg border border-border bg-surface-raised px-4 py-3">
      <span className="text-sm font-medium text-foreground">{k.keyword}</span>
      <div className="flex items-center gap-2">
        <span className={cn('text-sm font-semibold', scoreColor)}>{k.volume_score}</span>
        <span className="text-xs text-muted-foreground">
          {t('pages.keywordAnalyzer.volumeScore', 'Search Volume')}
        </span>
        {k.trend && (
          <span
            className={cn(
              'rounded px-1.5 py-0.5 text-xs font-medium',
              k.trend === 'up' && 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
              k.trend === 'down' && 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400',
              (k.trend === 'stable' || !['up', 'down'].includes(k.trend)) &&
                'bg-muted text-muted-foreground'
            )}
          >
            {trendLabel}
          </span>
        )}
        {launchId && (
          <button
            type="button"
            onClick={handleFavorite}
            disabled={loading}
            title={isFavorited ? t('pages.keywordAnalyzer.unfavorite', 'Remover favorito') : t('pages.keywordAnalyzer.favorite', 'Salvar keyword')}
            className={cn(
              'ml-1 rounded p-1 transition-colors disabled:opacity-50',
              isFavorited
                ? 'text-amber-500 hover:text-amber-600'
                : 'text-muted-foreground hover:text-amber-500'
            )}
          >
            {loading ? (
              <Loader2 className="size-3.5 animate-spin" />
            ) : (
              <Star className={cn('size-3.5', isFavorited && 'fill-current')} />
            )}
          </button>
        )}
      </div>
    </div>
  )
}

export function KeywordAnalyzer() {
  useLocale()
  const searchParams = useSearchParams()
  const launchIdFromUrl = searchParams.get('launch_id') ?? ''

  const [launchId, setLaunchId] = useState(launchIdFromUrl)
  const [seedInput, setSeedInput] = useState('')
  const [keywords, setKeywords] = useState<KeywordSuggestionItem[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [country, setCountry] = useState('BR')
  const [savedKeywords, setSavedKeywords] = useState<KeywordFavoriteItem[]>([])

  const favoritedSet = new Set(savedKeywords.map((k) => k.keyword))

  // Se não veio launch_id pela URL, busca o lançamento ativo do usuário
  useEffect(() => {
    if (launchIdFromUrl) {
      setLaunchId(launchIdFromUrl)
      return
    }
    listLaunches()
      .then((res) => {
        if (res.active_launch_id) setLaunchId(res.active_launch_id)
      })
      .catch(() => {})
  }, [launchIdFromUrl])

  useEffect(() => {
    if (!launchId) return
    getKeywordFavorites(launchId)
      .then((items) => setSavedKeywords(items))
      .catch(() => {})
  }, [launchId])

  const handleAnalyze = async () => {
    const seed = seedInput.trim()
    if (!seed || loading) return
    setLoading(true)
    setError(null)
    setKeywords([])
    try {
      const res = await suggestKeywords(seed, { country, max_suggestions: 20 })
      setKeywords(res.keywords)
      if (launchId) {
        incrementValidationSearch(launchId).catch(() => {})
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : t('common.error', 'Erro'))
    } finally {
      setLoading(false)
    }
  }

  const handleToggleFavorite = (keyword: string, nowFavorited: boolean, item?: KeywordSuggestionItem) => {
    setSavedKeywords((prev) => {
      if (nowFavorited && item) {
        if (prev.some((k) => k.keyword === keyword)) return prev
        return [{ keyword, volume_score: item.volume_score, trend: item.trend ?? null }, ...prev]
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

  const avgScore = keywords.length > 0
    ? Math.round(keywords.reduce((s, k) => s + k.volume_score, 0) / keywords.length)
    : null

  return (
    <div className="min-w-0 space-y-6">
      <div className="rounded-xl border border-border bg-surface-raised p-4 sm:p-6">
        <h2 className="mb-2 text-xl font-semibold text-foreground">
          {t('pages.keywordAnalyzer.title', 'Keyword Analyzer')}
        </h2>
        <p className="mb-6 text-sm text-foreground-subtle">
          {t(
            'pages.keywordAnalyzer.subtitle',
            'Mede o interesse do público. Digite um termo-semente e veja variações long-tail com Search Volume Score (0-100).'
          )}
        </p>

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
          <p className="text-sm font-medium text-foreground">
            {t('pages.keywordAnalyzer.resultsTitle', 'Variações long-tail (o que as pessoas buscam)')}
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            {keywords.map((k) => (
              <KeywordCard
                key={k.keyword}
                k={k}
                launchId={launchId || undefined}
                isFavorited={favoritedSet.has(k.keyword)}
                onToggle={handleToggleFavorite}
              />
            ))}
          </div>
        </div>
      ) : null}

      {/* Seção de Keywords Salvas */}
      {launchId && savedKeywords.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 sm:p-6">
          <div className="mb-3 flex items-center gap-2">
            <Star className="size-4 fill-amber-500 text-amber-500" />
            <h3 className="text-sm font-semibold text-foreground">
              {t('pages.keywordAnalyzer.savedTitle', 'Keywords Salvas')}
              <span className="ml-2 rounded-full bg-amber-500/20 px-2 py-0.5 text-xs text-amber-600">
                {savedKeywords.length}
              </span>
            </h3>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {savedKeywords.map((k) => {
              const scoreColor =
                (k.volume_score ?? 0) >= 70 ? 'text-green-600' :
                (k.volume_score ?? 0) >= 40 ? 'text-amber-600' : 'text-muted-foreground'
              const trendLabel =
                k.trend === 'up' ? t('pages.keywordAnalyzer.trendUp', '↑') :
                k.trend === 'down' ? t('pages.keywordAnalyzer.trendDown', '↓') :
                k.trend === 'stable' ? t('pages.keywordAnalyzer.trendStable', '→') : k.trend
              return (
                <div
                  key={k.keyword}
                  className="flex items-center justify-between rounded-lg border border-amber-500/20 bg-surface-raised px-4 py-3"
                >
                  <span className="text-sm font-medium text-foreground">{k.keyword}</span>
                  <div className="flex items-center gap-2">
                    {k.volume_score != null && (
                      <span className={cn('text-sm font-semibold', scoreColor)}>{k.volume_score}</span>
                    )}
                    {k.trend && (
                      <span className={cn(
                        'rounded px-1.5 py-0.5 text-xs font-medium',
                        k.trend === 'up' && 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
                        k.trend === 'down' && 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400',
                        (k.trend === 'stable' || !['up', 'down'].includes(k.trend)) && 'bg-muted text-muted-foreground'
                      )}>
                        {trendLabel}
                      </span>
                    )}
                    <button
                      type="button"
                      onClick={() => handleRemoveSaved(k.keyword)}
                      title={t('pages.keywordAnalyzer.unfavorite', 'Remover favorito')}
                      className="ml-1 rounded p-1 text-muted-foreground transition-colors hover:text-destructive"
                    >
                      <X className="size-3.5" />
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
