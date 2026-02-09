'use client'

import { useState, useEffect } from 'react'
import { Trophy, TrendingUp, Users, Eye, Filter, ChevronDown, Globe, Star } from 'lucide-react'
import { getChannelRanking, getCategoryRanking, getGlobalRanking, getGrowthRanking, type ChannelRanking, type RankingFilters } from '@/lib/api/ranking'
import { getSuggestedCategories } from '@/lib/utils/category-auto'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { toast } from '@/lib/utils/toast'

const CATEGORIES = ['Todas', ...getSuggestedCategories()]
const SORT_OPTIONS = [
  { value: 'subscribers', label: 'Inscritos' },
  { value: 'views', label: 'Visualizações' },
  { value: 'growth', label: 'Crescimento' },
  { value: 'grade', label: 'Nota' },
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

  const [filters, setFilters] = useState<RankingFilters>({
    category: '',
    country: '',
    min_subscribers: undefined,
    max_subscribers: undefined,
    sort_by: 'subscribers',
    order: 'desc'
  })
  const [growthFilter, setGrowthFilter] = useState<'all' | 'growing' | 'declining'>('all')

  const fetchRanking = async (reset = false) => {
    setLoading(true)
    try {
      const rankingFilters: RankingFilters = {
        category: category === 'Todas' ? undefined : category,
        sort_by: sortBy,
        order,
        min_subscribers: minSubs ? parseInt(minSubs) : undefined,
        max_subscribers: maxSubs ? parseInt(maxSubs) : undefined,
        limit: 50,
        offset: reset ? 0 : page * 50,
      }

      // Aplicar filtro de crescimento se necessário
      let filteredChannels = []
      const response = await getChannelRanking(rankingFilters)
      
      if (growthFilter === 'growing') {
        filteredChannels = response.channels.filter(ch => ch.growth_7d > 0)
      } else if (growthFilter === 'declining') {
        filteredChannels = response.channels.filter(ch => ch.growth_7d < 0)
      } else {
        filteredChannels = response.channels
      }
      
      if (reset) {
        setChannels(filteredChannels)
        setPage(0)
      } else {
        setChannels(prev => [...prev, ...filteredChannels])
      }
      
      setTotal(filteredChannels.length)
      setHasMore(filteredChannels.length >= 50)
    } catch (error) {
      toast.error('Erro ao carregar ranking', { description: (error as Error).message })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchRanking(true)
  }, [category, sortBy, order, minSubs, maxSubs, growthFilter])

  const loadMore = () => {
    setPage(prev => prev + 1)
    fetchRanking(false)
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
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4">
        <div className="flex items-center gap-3">
          <Trophy className="size-6 text-brand" />
          <h1 className="text-xl font-semibold text-foreground">Ranking de Canais</h1>
        </div>
        
        <p className="text-sm text-foreground-subtle">
          Explore os melhores canais do YouTube por categoria, crescimento e desempenho
        </p>
      </div>

      {/* Filtros Rápidos */}
        <div className="mb-6 flex flex-wrap gap-2">
          <button
            onClick={() => {
              if (growthFilter === 'all') {
                setGrowthFilter('growing')
              } else if (growthFilter === 'growing') {
                setGrowthFilter('all')
              } else {
                setGrowthFilter('all')
              }
              fetchRanking(true)
            }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              growthFilter === 'all' 
                ? 'bg-brand text-white' 
                : growthFilter === 'growing'
                ? 'bg-green-100 text-green-700 border border-green-200'
                : 'bg-surface border border-border text-foreground hover:bg-surface-overlay'
            }`}
          >
            {growthFilter === 'all' ? '🌍 Todos' : growthFilter === 'growing' ? '✅ Crescentes' : '🌍 Global'}
          </button>
          
          <button
            onClick={() => {
              if (growthFilter === 'all') {
                setGrowthFilter('declining')
              } else if (growthFilter === 'declining') {
                setGrowthFilter('all')
              } else {
                setGrowthFilter('all')
              }
              fetchRanking(true)
            }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              growthFilter === 'declining'
                ? 'bg-red-100 text-red-700 border border-red-200'
                : 'bg-surface border border-border text-foreground hover:bg-surface-overlay'
            }`}
          >
            {growthFilter === 'declining' ? '❌ Decrescentes' : '📉 Decrescentes'}
          </button>
        </div>

      <div className="flex flex-col lg:flex-row gap-4 mb-6">
        {/* Filtros Avançados */}
        <div className="flex-1">
          <button
            onClick={() => setShowFilters(!showFilters)}
            className="w-full lg:w-auto px-4 py-2 bg-surface border border-border rounded-lg text-sm font-medium text-foreground hover:bg-surface-overlay transition-colors flex items-center justify-center lg:justify-start gap-2"
          >
            <Filter className="size-4" />
            Filtros Avançados
            <ChevronDown className={`size-4 transition-transform ${showFilters ? 'rotate-180' : ''}`} />
          </button>
        </div>

        <div className="flex gap-2">
          <Button
            variant={category === 'Todas' ? 'default' : 'outline'}
            size="sm"
            onClick={() => setCategory('Todas')}
          >
            <Globe className="size-4 mr-1" />
            Global
          </Button>
          
          <Button
            variant={sortBy === 'growth' ? 'default' : 'outline'}
            size="sm"
            onClick={() => {
              setSortBy('growth')
              setOrder('desc')
            }}
          >
            <TrendingUp className="size-4 mr-1" />
            Crescimento
          </Button>
        </div>
      </div>

      {/* Painel de Filtros Expandido */}
      {showFilters && (
        <div className="rounded-lg border border-border bg-surface p-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">Categoria</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              >
                {CATEGORIES.map(cat => (
                  <option key={cat} value={cat}>{cat}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">Ordenar por</label>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as RankingFilters['sort_by'])}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              >
                {SORT_OPTIONS.map(option => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">Mín. Inscritos</label>
              <Input
                type="number"
                placeholder="Ex: 10000"
                value={minSubs}
                onChange={(e) => setMinSubs(e.target.value)}
                className="text-sm"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">Máx. Inscritos</label>
              <Input
                type="number"
                placeholder="Ex: 1000000"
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
        <div className="rounded-lg border border-border bg-surface p-4">
          <div className="flex items-center gap-2">
            <Users className="size-4 text-brand" />
            <span className="text-sm text-foreground-subtle">Total</span>
          </div>
          <div className="mt-1 text-lg font-semibold text-foreground">
            {formatNumber(total)}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4">
          <div className="flex items-center gap-2">
            <Trophy className="size-4 text-yellow-500" />
            <span className="text-sm text-foreground-subtle">Top 100</span>
          </div>
          <div className="mt-1 text-lg font-semibold text-foreground">
            {channels.slice(0, 100).length}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4">
          <div className="flex items-center gap-2">
            <Star className="size-4 text-green-500" />
            <span className="text-sm text-foreground-subtle">Nota Média</span>
          </div>
          <div className="mt-1 text-lg font-semibold text-foreground">
            {channels.length > 0 
              ? (channels.reduce((acc, ch) => acc + parseFloat(ch.grade.replace(/[^\d.]/g, '') || '0'), 0) / channels.length).toFixed(1)
              : '0'
            }
          </div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4">
          <div className="flex items-center gap-2">
            <TrendingUp className="size-4 text-blue-500" />
            <span className="text-sm text-foreground-subtle">Crescimento Médio</span>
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
      <div className="rounded-lg border border-border bg-surface overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-surface border-b border-border">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">#</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">Canal</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">Categoria</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">Inscritos</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">Visualizações</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">Nota</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-foreground-subtle uppercase tracking-wider">Crescimento 30d</th>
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
                        <Trophy className={`size-4 ${
                          index === 0 ? 'text-yellow-500' : 
                          index === 1 ? 'text-gray-400' : 
                          'text-orange-600'
                        }`} />
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-4">
                    <div className="flex items-center gap-3">
                      <img
                        src={channel.thumbnail_url}
                        alt={channel.title}
                        className="size-10 rounded-full object-cover"
                      />
                      <div>
                        <div className="font-medium text-foreground line-clamp-1">
                          {channel.title}
                        </div>
                        <div className="text-xs text-foreground-subtle">
                          {channel.video_count} vídeos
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
                    <span className={`font-medium ${
                      channel.growth_30d >= 0 ? 'text-green-600' : 'text-red-600'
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
            <p className="text-foreground-subtle">Nenhum canal encontrado com os filtros selecionados</p>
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
