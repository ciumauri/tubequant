'use client'

import { useState, useEffect } from 'react'
import { Trophy, TrendingUp, Users, Eye, Filter, ChevronDown, Globe, Star } from 'lucide-react'
import { getChannelRanking, type ChannelRanking, type RankingFilters } from '@/lib/api/ranking'
import { getSuggestedCategories } from '@/lib/utils/category-auto'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { toast } from '@/lib/utils/toast'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const CATEGORIES_ALL = 'Todas'
const CATEGORIES = [CATEGORIES_ALL, ...getSuggestedCategories()]
const SORT_OPTIONS = [
  { value: 'subscribers' as const, labelKey: 'subscribers' },
  { value: 'views' as const, labelKey: 'views' },
  { value: 'growth' as const, labelKey: 'growth' },
  { value: 'grade' as const, labelKey: 'grade' },
]

const GRADE_COLORS: Record<string, string> = {
  'A+': 'bg-green-500',
  'A': 'bg-green-400',
  'A-': 'bg-green-300',
  'B+': 'bg-blue-400',
  'B': 'bg-blue-300',
  'B-': 'bg-blue-200',
  'C+': 'bg-yellow-400',
  'C': 'bg-yellow-300',
  'C-': 'bg-yellow-200',
  'D+': 'bg-orange-400',
  'D': 'bg-orange-300',
  'D-': 'bg-orange-200',
  'F': 'bg-red-500',
}

export function RankingPage() {
  useLocale()
  const [channels, setChannels] = useState<ChannelRanking[]>([])
  const [loading, setLoading] = useState(true)
  const [total, setTotal] = useState(0)
  const [hasMore, setHasMore] = useState(false)
  const [page, setPage] = useState(0)

  // Filtros
  const [category, setCategory] = useState('Todas')
  const [sortBy, setSortBy] = useState<RankingFilters['sort_by']>('subscribers')
  const [order, setOrder] = useState<'asc' | 'desc'>('desc')
  const [minSubs, setMinSubs] = useState('')
  const [maxSubs, setMaxSubs] = useState('')

  const [showFilters, setShowFilters] = useState(false)
  const [globalActive, setGlobalActive] = useState(false)
  const [growthFilter, setGrowthFilter] = useState<'all' | 'growing' | 'declining'>('all')

  /** Overrides usados na requisição quando o usuário clica em Global/Crescimento/Ordem (evita estado atrasado). */
  type FetchOverrides = {
    globalActive?: boolean
    sortBy?: RankingFilters['sort_by']
    order?: 'asc' | 'desc'
    offset?: number
  }

  useEffect(() => {
    fetchRanking(true)
  }, [category, sortBy, order, minSubs, maxSubs, globalActive, growthFilter])

  const fetchRanking = async (reset = false, overrides?: FetchOverrides) => {
    setLoading(true)
    try {
      const useGlobal = overrides?.globalActive ?? globalActive
      const useSortBy = overrides?.sortBy ?? sortBy
      const useOrder = overrides?.order ?? order
      const effectiveCategory = useGlobal ? CATEGORIES_ALL : category
      const offsetValue = overrides?.offset ?? (reset ? 0 : page * 50)
      const rankingFilters: RankingFilters = {
        category: effectiveCategory === CATEGORIES_ALL ? undefined : effectiveCategory,
        sort_by: useSortBy,
        order: useOrder,
        min_subscribers: minSubs ? parseInt(minSubs) : undefined,
        max_subscribers: maxSubs ? parseInt(maxSubs) : undefined,
        limit: 50,
        offset: offsetValue,
      }

      const response = await getChannelRanking(rankingFilters)
      let filteredChannels = response.channels
      if (growthFilter === 'growing') {
        filteredChannels = response.channels.filter(ch => ch.growth_7d > 0)
      } else if (growthFilter === 'declining') {
        filteredChannels = response.channels.filter(ch => ch.growth_7d < 0)
      }

      if (reset) {
        setChannels(filteredChannels)
        setPage(0)
      } else {
        setChannels(prev => [...prev, ...filteredChannels])
      }
      setTotal(response.total)
      setHasMore(response.has_more ?? filteredChannels.length >= 50)
    } catch (error) {
      toast.error(t('pages.ranking.loadError', 'Erro ao carregar ranking'), { description: (error as Error).message })
    } finally {
      setLoading(false)
    }
  }

  const loadMore = () => {
    const nextPage = page + 1
    setPage(nextPage)
    fetchRanking(false, { offset: nextPage * 50 })
  }

  const formatNumber = (num: number) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`
    return num.toLocaleString('pt-BR')
  }

  const formatGrowth = (growth: number) => {
    const formatted = growth.toFixed(1)
    return growth >= 0 ? `+${formatted}%` : `${formatted}%`
  }

  return (
    <div data-slot="ranking-page" className="flex min-w-0 flex-col gap-6">
      {/* Filtros: Global, Crescimento, Ordem (refetch imediato com parâmetros corretos) */}
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <Button
          variant={globalActive ? 'default' : 'outline'}
          size="sm"
          onClick={() => {
            const next = !globalActive
            setGlobalActive(next)
            if (next) setCategory(CATEGORIES_ALL)
            fetchRanking(true, { globalActive: next })
          }}
        >
          <Globe className="size-4 mr-1" />
          {t('pages.ranking.global', 'Global')}
        </Button>

        <Button
          variant={sortBy === 'growth' ? 'default' : 'outline'}
          size="sm"
          onClick={() => {
            const nextSort = sortBy === 'growth' ? 'subscribers' : 'growth'
            setSortBy(nextSort)
            setOrder('desc')
            fetchRanking(true, { sortBy: nextSort, order: 'desc' })
          }}
        >
          <TrendingUp className="size-4 mr-1" />
          {t('pages.ranking.growth', 'Crescimento')}
        </Button>

        <span className="text-sm text-foreground-subtle mx-1">{t('pages.ranking.orderLabel', 'Ordem:')}</span>
        <Button
          variant={order === 'desc' ? 'default' : 'outline'}
          size="sm"
          onClick={() => {
            setOrder('desc')
            fetchRanking(true, { order: 'desc' })
          }}
        >
          {t('pages.ranking.orderDesc', 'Decrescente')}
        </Button>
        <Button
          variant={order === 'asc' ? 'default' : 'outline'}
          size="sm"
          onClick={() => {
            setOrder('asc')
            fetchRanking(true, { order: 'asc' })
          }}
        >
          {t('pages.ranking.orderAsc', 'Crescente')}
        </Button>

        <button
          onClick={() => setShowFilters(!showFilters)}
          className="flex items-center gap-2 rounded-lg border border-border bg-surface px-3 py-2 text-xs font-medium text-foreground transition-colors hover:bg-surface-overlay sm:ml-2 sm:px-4 sm:text-sm"
        >
          <Filter className="size-4 shrink-0" />
          <span className="hidden sm:inline">{t('pages.ranking.advancedFilters', 'Filtros Avançados')}</span>
          <span className="sm:hidden">{t('pages.ranking.filtersShort', 'Filtros')}</span>
          <ChevronDown className={`size-4 shrink-0 transition-transform ${showFilters ? 'rotate-180' : ''}`} />
        </button>
      </div>

      {/* Filtro por crescimento (crescentes / decrescentes) */}
      <div className="flex flex-wrap gap-2 mb-4">
        <Button
          variant={growthFilter === 'growing' ? 'default' : 'outline'}
          size="sm"
          onClick={() => setGrowthFilter(prev => prev === 'growing' ? 'all' : 'growing')}
        >
          {t('pages.ranking.growing7d', 'Crescentes (7d)')}
        </Button>
        <Button
          variant={growthFilter === 'declining' ? 'default' : 'outline'}
          size="sm"
          onClick={() => setGrowthFilter(prev => prev === 'declining' ? 'all' : 'declining')}
        >
          {t('pages.ranking.declining7d', 'Decrescentes (7d)')}
        </Button>
      </div>

      {/* Painel de Filtros Expandido */}
      {showFilters && (
        <div className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">{t('pages.ranking.nicheLabel', 'Nicho')}</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
              >
                {CATEGORIES.map(cat => (
                  <option key={cat} value={cat}>{cat === CATEGORIES_ALL ? t('pages.ranking.all', 'Todas') : cat}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">{t('pages.ranking.sortBy', 'Ordenar por')}</label>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as RankingFilters['sort_by'])}
                className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
              >
                {SORT_OPTIONS.map(option => (
                  <option key={option.value} value={option.value}>{t(`pages.ranking.${option.labelKey}` as 'pages.ranking.subscribers', option.labelKey === 'subscribers' ? 'Inscritos' : option.labelKey === 'views' ? 'Visualizações' : option.labelKey === 'growth' ? 'Crescimento' : 'Nota')}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">{t('pages.ranking.minSubsLabel', 'Mín. Inscritos')}</label>
              <Input
                type="number"
                placeholder={t('rankingExt.minSubsPlaceholder', 'Ex: 10000')}
                value={minSubs}
                onChange={(e) => setMinSubs(e.target.value)}
                className="text-sm"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">{t('pages.ranking.maxSubsLabel', 'Máx. Inscritos')}</label>
              <Input
                type="number"
                placeholder={t('rankingExt.maxSubsPlaceholder', 'Ex: 1000000')}
                value={maxSubs}
                onChange={(e) => setMaxSubs(e.target.value)}
                className="text-sm"
              />
            </div>
          </div>
        </div>
      )}

      {/* Estatísticas */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <div className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
          <div className="flex items-center gap-2">
            <Users className="size-4 text-brand" />
            <span className="text-sm text-foreground-subtle">Total</span>
          </div>
          <div className="mt-1 text-lg font-semibold text-foreground">
            {formatNumber(total)}
          </div>
        </div>

        <div className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
          <div className="flex items-center gap-2">
            <Trophy className="size-4 text-yellow-500" />
            <span className="text-sm text-foreground-subtle">Top 100</span>
          </div>
          <div className="mt-1 text-lg font-semibold text-foreground">
            {channels.slice(0, 100).length}
          </div>
        </div>

        <div className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
          <div className="flex items-center gap-2">
            <Star className="size-4 text-green-500" />
            <span className="text-sm text-foreground-subtle">{t('pages.ranking.avgScore', 'Nota Média')}</span>
          </div>
          <div className="mt-1 text-lg font-semibold text-foreground">
            {channels.length > 0
              ? (channels.reduce((acc, ch) => acc + parseFloat(ch.grade.replace(/[^\d.]/g, '') || '0'), 0) / channels.length).toFixed(1)
              : '0'
            }
          </div>
        </div>

        <div className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
          <div className="flex items-center gap-2">
            <TrendingUp className="size-4 text-blue-500" />
            <span className="text-sm text-foreground-subtle">{t('pages.ranking.avgGrowth', 'Crescimento Médio')}</span>
          </div>
          <div className="mt-1 text-lg font-semibold text-foreground">
            {channels.length > 0
              ? formatGrowth(channels.reduce((acc, ch) => acc + ch.growth_30d, 0) / channels.length)
              : '0%'
            }
          </div>
        </div>
      </div>

      {/* Tabela de Ranking */}
      <div className="rounded-xl border border-border bg-surface-raised overflow-hidden transition-all duration-300">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-surface border-b border-border">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">#</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">{t('pages.ranking.channelCol', 'Canal')}</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">{t('pages.ranking.nicheLabel', 'Nicho')}</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">{t('pages.ranking.subscribersCol', 'Inscritos')}</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">{t('pages.ranking.viewsCol', 'Visualizações')}</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">{t('pages.ranking.gradeCol', 'Nota')}</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">{t('pages.ranking.growth30d', 'Crescimento 30d')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {channels.map((channel, index) => (
                <tr key={channel.channel_id} className="hover:bg-accent/50 transition-colors">
                  <td className="px-4 py-4 text-sm">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-foreground">
                        {page * 50 + index + 1}
                      </span>
                      {index < 3 && (
                        <Trophy className={`size-4 ${index === 0 ? 'text-yellow-500' :
                            index === 1 ? 'text-gray-400' :
                              'text-orange-600'
                          }`} />
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-4">
                    <div className="flex items-center gap-3">
                      {channel.thumbnail_url ? (
                        <img
                          src={channel.thumbnail_url}
                          alt={channel.title}
                          className="size-10 rounded-full object-cover"
                        />
                      ) : (
                        <div className="size-10 shrink-0 rounded-full bg-muted" aria-hidden />
                      )}
                      <div>
                        <div className="font-medium text-foreground line-clamp-1">
                          {channel.title}
                        </div>
                        <div className="text-xs text-foreground-subtle">
                          {channel.video_count} {t('pages.ranking.videosWord', 'vídeos')}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4 text-sm text-foreground">
                    {channel.category || '—'}
                  </td>
                  <td className="px-4 py-4 text-sm font-medium text-foreground">
                    {formatNumber(channel.sub_count)}
                  </td>
                  <td className="px-4 py-4 text-sm text-foreground">
                    {formatNumber(channel.view_count)}
                  </td>
                  <td className="px-4 py-4">
                    <div className="flex items-center gap-2">
                      <div className={`size-2 rounded-full ${GRADE_COLORS[channel.grade] || 'bg-gray-400'}`} />
                      <span className="text-sm font-medium text-foreground">
                        {channel.grade}
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-4 text-sm">
                    <span className={`font-medium ${channel.growth_30d >= 0 ? 'text-green-600' : 'text-red-600'
                      }`}>
                      {formatGrowth(channel.growth_30d)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {loading && (
          <div className="flex justify-center py-8">
            <div className="size-6 animate-spin rounded-full border-2 border-brand border-t-transparent" />
          </div>
        )}

        {!loading && channels.length === 0 && (
          <div className="text-center py-8">
            <p className="text-foreground-subtle">{t('pages.ranking.noChannelsForFilters', 'Nenhum canal encontrado com os filtros selecionados')}</p>
          </div>
        )}

        {!loading && hasMore && (
          <div className="flex justify-center py-4">
            <Button onClick={loadMore} variant="outline">
              Carregar mais
            </Button>
          </div>
        )}
      </div>
    </div>
  )
}
