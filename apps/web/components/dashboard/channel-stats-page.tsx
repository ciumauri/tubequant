'use client'

import { useState, useEffect } from 'react'
import { useParams, useRouter } from 'next/navigation'
import {
  TrendingUp,
  Users,
  Eye,
  Calendar,
  BarChart3,
  Star,
  Trophy,
  Target,
  Play,
  DollarSign,
  Clock,
  ArrowUp,
  ArrowDown,
  Minus
} from 'lucide-react'
import { getChannelGrade, getSimilarChannels, compareChannels, type ChannelGrade } from '@/lib/api/ranking'
import { listChannels, getChannelGrowthHistory, type Channel, type GrowthHistoryEntry } from '@/lib/api/channels'
import { Button } from '@/components/ui/button'
import { toast } from '@/lib/utils/toast'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

type CompareResult = Awaited<ReturnType<typeof compareChannels>>

interface ChannelStats extends Channel {
  grade?: string;
  global_rank?: number;
  category_rank?: number;
  country_rank?: number;
  estimated_monthly_earnings?: number;
  estimated_yearly_earnings?: number;
  subscribers_gained_30d?: number;
  views_gained_30d?: number;
  created_at?: string;
}

export function ChannelStatsPage() {
  useLocale()
  const params = useParams()
  const router = useRouter()
  const channelIdFromRoute = params.id as string | undefined
  const [selectedChannelId, setSelectedChannelId] = useState<string | null>(channelIdFromRoute ?? null)
  const channelId = channelIdFromRoute ?? selectedChannelId

  const [channelList, setChannelList] = useState<Channel[]>([])
  const [channel, setChannel] = useState<ChannelStats | null>(null)
  const [grade, setGrade] = useState<ChannelGrade | null>(null)
  const [similarChannels, setSimilarChannels] = useState<ChannelStats[]>([])
  const [similarError, setSimilarError] = useState<string | null>(null)
  const [growthHistory, setGrowthHistory] = useState<GrowthHistoryEntry[]>([])
  const [loadingGrowth, setLoadingGrowth] = useState(false)
  const [loading, setLoading] = useState(true)
  const [loadingList, setLoadingList] = useState(true)
  const [activeTab, setActiveTab] = useState<'overview' | 'growth' | 'similar' | 'compare'>('overview')
  const [compareChannelId, setCompareChannelId] = useState<string | null>(null)
  const [compareResult, setCompareResult] = useState<CompareResult | null>(null)
  const [loadingCompare, setLoadingCompare] = useState(false)

  // Carregar lista de canais quando abrimos Estatísticas sem ID na URL (menu lateral)
  useEffect(() => {
    if (channelIdFromRoute) {
      setLoadingList(false)
      return
    }
    const loadChannels = async () => {
      setLoadingList(true)
      try {
        const list = await listChannels()
        setChannelList(list)
        if (list.length === 1 && !selectedChannelId) setSelectedChannelId(list[0].id)
      } catch (e) {
        toast.error(t('channelStats.loadChannelsError', 'Erro ao carregar canais'), { description: (e as Error).message })
      } finally {
        setLoadingList(false)
      }
    }
    loadChannels()
  }, [channelIdFromRoute])

  useEffect(() => {
    const fetchChannelData = async () => {
      if (!channelId) {
        setLoading(false)
        return
      }

      setLoading(true)
      setChannel(null)
      setGrade(null)
      setSimilarChannels([])
      setSimilarError(null)
      setGrowthHistory([])
      setCompareResult(null)
      try {
        const channels = await listChannels()
        setChannelList(channels)
        const channelData = channels.find(ch => ch.id === channelId)

        if (!channelData) {
          toast.error(t('channelStats.channelNotFound', 'Canal não encontrado'))
          if (channelIdFromRoute) router.push('/dashboard/rastreador-canais')
          return
        }

        setChannel(channelData)

        try {
          const gradeData = await getChannelGrade(channelId)
          setGrade(gradeData)
        } catch (error) {
          console.warn('Não foi possível obter grade do canal:', error)
        }

        try {
          const similar = await getSimilarChannels(channelId)
          setSimilarError(null)
          setSimilarChannels(similar.map(ch => ({
            id: ch.channel_id,
            user_id: '',
            title: ch.title,
            thumbnail_url: ch.thumbnail_url,
            sub_count: ch.sub_count,
            view_count: ch.view_count,
            video_count: ch.video_count,
            category: ch.category,
            custom_url: '',
            avg_views_baseline: 0,
            subscribers_gained_7d: 0,
            views_gained_7d: 0,
            last_updated: new Date().toISOString(),
            estimated_earnings_min_usd: 0,
            estimated_earnings_max_usd: 0,
            grade: ch.grade,
            global_rank: ch.global_rank,
            category_rank: ch.category_rank || undefined,
            country_rank: ch.country_rank || undefined,
            estimated_monthly_earnings: ch.estimated_monthly_earnings,
            created_at: ch.created_at,
          } as ChannelStats)))
        } catch (error) {
          setSimilarError((error as Error).message)
          setSimilarChannels([])
        }
      } catch (error) {
        toast.error(t('channelStats.loadChannelError', 'Erro ao carregar dados do canal'), { description: (error as Error).message })
      } finally {
        setLoading(false)
      }
    }

    fetchChannelData()
  }, [channelId, channelIdFromRoute, router])

  // Histórico de crescimento (aba Crescimento)
  useEffect(() => {
    if (!channelId) return
    let cancelled = false
    setLoadingGrowth(true)
    getChannelGrowthHistory(channelId, 30)
      .then((data) => {
        if (!cancelled) setGrowthHistory(data)
      })
      .catch(() => {
        if (!cancelled) setGrowthHistory([])
      })
      .finally(() => {
        if (!cancelled) setLoadingGrowth(false)
      })
    return () => { cancelled = true }
  }, [channelId])

  const formatNumber = (num: number | null | undefined) => {
    if (num == null) return '—'
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`
    return num.toLocaleString('pt-BR')
  }

  const formatGrowth = (growth: number | null | undefined) => {
    if (growth == null) return '—'
    const formatted = growth.toFixed(1)
    return growth >= 0 ? `+${formatted}%` : `${formatted}%`
  }

  const getGrowthIcon = (growth: number | null | undefined) => {
    if (growth == null) return <Minus className="size-4" />
    if (growth > 0) return <ArrowUp className="size-4 text-green-600" />
    if (growth < 0) return <ArrowDown className="size-4 text-red-600" />
    return <Minus className="size-4" />
  }

  const getGradeColor = (grade: string) => {
    if (grade.startsWith('A')) return 'text-green-600'
    if (grade.startsWith('B')) return 'text-blue-600'
    if (grade.startsWith('C')) return 'text-yellow-600'
    if (grade.startsWith('D')) return 'text-orange-600'
    return 'text-red-600'
  }

  const formatNum = (num: number | null | undefined) => {
    if (num == null) return '—'
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`
    return num.toLocaleString('pt-BR')
  }

  // Sem ID na URL: mostrar seletor de canal (Estatísticas abertas pelo menu)
  if (!channelIdFromRoute) {
    if (loadingList) {
      return (
        <div className="flex min-h-[400px] items-center justify-center">
          <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
        </div>
      )
    }
    if (channelList.length === 0) {
      return (
        <div className="rounded-xl border border-border bg-surface-raised p-8 text-center">
          <h2 className="text-lg font-semibold text-foreground">{t('channelStats.channelStatsTitle', 'Estatísticas do Canal')}</h2>
          <p className="mt-2 text-foreground-subtle">
            Você ainda não tem canais rastreados. Adicione canais no Rastreador de Canais para ver estatísticas.
          </p>
          <Button
            className="mt-4"
            variant="default"
            onClick={() => router.push('/dashboard/rastreador-canais')}
          >
            Ir para Rastreador de Canais
          </Button>
        </div>
      )
    }
    if (!channelId && channelList.length > 0) {
      return (
        <div className="space-y-6">
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {channelList.map((ch) => (
              <button
                key={ch.id}
                type="button"
                onClick={() => setSelectedChannelId(ch.id)}
                className="flex items-center gap-3 rounded-xl border border-border bg-surface-raised p-4 text-left transition-all duration-300 hover:shadow-md hover:border-brand/20"
              >
                {ch.thumbnail_url ? (
                  <img
                    src={ch.thumbnail_url}
                    alt={ch.title || ''}
                    className="size-12 rounded-full object-cover"
                  />
                ) : (
                  <div className="size-12 shrink-0 rounded-full bg-muted" aria-hidden />
                )}
                <div className="min-w-0 flex-1">
                  <div className="font-medium text-foreground truncate">{ch.title}</div>
                  <div className="text-sm text-foreground-subtle">
                    {formatNum(ch.sub_count)} inscritos · {ch.video_count ?? 0} vídeos
                  </div>
                </div>
              </button>
            ))}
          </div>
        </div>
      )
    }
  }

  if (loading) {
    return (
      <div
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-surface-raised py-16"
        data-slot="channel-stats-loading"
      >
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
        <p className="mt-3 text-sm text-foreground-subtle">{t('channelStats.loadingChannel', 'Carregando canal...')}</p>
      </div>
    )
  }

  if (!channel) {
    return (
      <div className="rounded-xl border border-border bg-surface-raised py-12 text-center">
        <p className="text-foreground-subtle">{t('channelStats.channelNotFound', 'Canal não encontrado')}</p>
      </div>
    )
  }

  return (
    <div data-slot="channel-stats-page" className="flex min-w-0 flex-col gap-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 flex-1 items-start gap-3 sm:gap-4">
          {channel.thumbnail_url ? (
            <img
              src={channel.thumbnail_url}
              alt={channel.title || ''}
              className="size-14 shrink-0 rounded-full object-cover sm:size-20"
            />
          ) : (
            <div className="size-14 shrink-0 rounded-full bg-muted sm:size-20" aria-hidden />
          )}
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-xl font-bold text-foreground sm:text-2xl">{channel.title}</h1>
            <p className="text-foreground-subtle mt-1">{channel.custom_url || channel.id}</p>

            <div className="mt-3 flex flex-wrap gap-4 text-sm">
              <div className="flex items-center gap-1">
                <Users className="size-4" />
                <span>{formatNumber(channel.sub_count)} inscritos</span>
              </div>
              <div className="flex items-center gap-1">
                <Eye className="size-4" />
                <span>{formatNumber(channel.view_count)} visualizações</span>
              </div>
              <div className="flex items-center gap-1">
                <Play className="size-4" />
                <span>{channel.video_count || 0} vídeos</span>
              </div>
              {channel.category && (
                <div className="rounded-full bg-accent px-2 py-1 text-xs">
                  {channel.category}
                </div>
              )}
            </div>
          </div>
        </div>

        {!channelIdFromRoute && channelList.length > 1 && (
          <Button variant="outline" size="sm" onClick={() => setSelectedChannelId(null)}>
            Trocar canal
          </Button>
        )}

        {grade && (
          <div className="text-center">
            <div className={`text-3xl font-bold ${getGradeColor(grade.grade)}`}>
              {grade.grade}
            </div>
            <div className="text-sm text-foreground-subtle">Nota</div>
            <div className="text-xs text-foreground-subtle mt-1">
              Score: {grade.score}/100
            </div>
          </div>
        )}
      </div>

      {/* Abas */}
      <div className="min-w-0 border-b border-border">
        <nav className="flex gap-4 overflow-x-auto py-1 sm:gap-6" aria-label={t('channelStats.tabAria', 'Abas do canal')}>
          {[
            { id: 'overview', label: t('channelStats.overview', 'Visão Geral'), icon: BarChart3 },
            { id: 'growth', label: 'Crescimento', icon: TrendingUp },
            { id: 'similar', label: 'Canais Similares', icon: Users },
            { id: 'compare', label: 'Comparar', icon: Target },
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`flex shrink-0 items-center gap-2 border-b-2 pb-3 text-xs font-medium transition-colors sm:text-sm ${activeTab === tab.id
                  ? 'border-brand text-foreground'
                  : 'border-transparent text-foreground-subtle hover:text-foreground'
                }`}
            >
              <tab.icon className="size-4 shrink-0" />
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Conteúdo das Abas */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Métricas Principais */}
          <div className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20">
            <h3 className="mb-4 flex items-center gap-2 font-semibold text-foreground">
              <BarChart3 className="size-5 text-brand" />
              Métricas Principais
            </h3>

            <div className="space-y-4">
              <div className="flex justify-between items-center">
                <span className="text-foreground-subtle">Inscritos Totais</span>
                <span className="font-semibold text-foreground">{formatNumber(channel.sub_count)}</span>
              </div>

              <div className="flex justify-between items-center">
                <span className="text-foreground-subtle">{t('channelStats.totalViews', 'Visualizações Totais')}</span>
                <span className="font-semibold text-foreground">{formatNumber(channel.view_count)}</span>
              </div>

              <div className="flex justify-between items-center">
                <span className="text-foreground-subtle">{t('channelStats.avgViews', 'Média de Visualizações')}</span>
                <span className="font-semibold text-foreground">{formatNumber(channel.avg_views_baseline)}</span>
              </div>

              <div className="flex justify-between items-center">
                <span className="text-foreground-subtle">{t('channelStats.creationDate', 'Data de Criação')}</span>
                <span className="font-semibold text-foreground">
                  {channel.created_at ? new Date(channel.created_at).toLocaleDateString('pt-BR') : '—'}
                </span>
              </div>
            </div>
          </div>

          {/* Crescimento Recente (dados do back: 7d; 30d do histórico se houver) */}
          <div className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20">
            <h3 className="mb-4 flex items-center gap-2 font-semibold text-foreground">
              <TrendingUp className="size-5 text-brand" />
              Crescimento Recente
            </h3>
            <div className="space-y-4">
              <div className="flex justify-between items-center">
                <div className="flex items-center gap-2">
                  <span className="text-foreground-subtle">Inscritos 7 dias</span>
                  {getGrowthIcon(channel.subscribers_gained_7d ?? null)}
                </div>
                <span className="font-semibold text-foreground">
                  {channel.subscribers_gained_7d != null ? formatNumber(channel.subscribers_gained_7d) : '—'}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <div className="flex items-center gap-2">
                  <span className="text-foreground-subtle">{t('channelStats.views7d', 'Visualizações 7 dias')}</span>
                  {getGrowthIcon(channel.views_gained_7d ?? null)}
                </div>
                <span className="font-semibold text-foreground">
                  {channel.views_gained_7d != null ? formatNumber(channel.views_gained_7d) : '—'}
                </span>
              </div>
              {growthHistory.length >= 2 && (() => {
                const first = growthHistory[0]
                const last = growthHistory[growthHistory.length - 1]
                const subs30 = last.sub_count - first.sub_count
                const views30 = last.view_count - first.view_count
                return (
                  <>
                    <div className="flex justify-between items-center">
                      <span className="text-foreground-subtle">{t('channelStats.subs30d', 'Inscritos ~30 dias (histórico)')}</span>
                      <span className="font-semibold text-foreground">{formatNumber(subs30)}</span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-foreground-subtle">{t('channelStats.views30d', 'Visualizações ~30 dias (histórico)')}</span>
                      <span className="font-semibold text-foreground">{formatNumber(views30)}</span>
                    </div>
                  </>
                )
              })()}
            </div>
          </div>

          {/* Grade Detalhada */}
          {grade && (
            <div className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20 lg:col-span-2">
              <h3 className="mb-4 flex items-center gap-2 font-semibold text-foreground">
                <Star className="size-5 text-brand" />
                Análise de Desempenho
              </h3>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div>
                  <div className="mb-2 flex justify-between">
                    <span className="text-foreground-subtle">Taxa de Crescimento</span>
                    <span className="font-medium">{grade.factors.growth_rate.toFixed(1)}%</span>
                  </div>
                  <div className="h-2 bg-border rounded-full overflow-hidden">
                    <div
                      className="h-full bg-brand transition-all duration-300"
                      style={{ width: `${grade.factors.growth_rate}%` }}
                    />
                  </div>
                </div>

                <div>
                  <div className="mb-2 flex justify-between">
                    <span className="text-foreground-subtle">Taxa de Engajamento</span>
                    <span className="font-medium">{grade.factors.engagement_rate.toFixed(1)}%</span>
                  </div>
                  <div className="h-2 bg-border rounded-full overflow-hidden">
                    <div
                      className="h-full bg-green-500 transition-all duration-300"
                      style={{ width: `${grade.factors.engagement_rate}%` }}
                    />
                  </div>
                </div>

                <div>
                  <div className="mb-2 flex justify-between">
                    <span className="text-foreground-subtle">{t('channelStats.consistency', 'Consistência')}</span>
                    <span className="font-medium">{grade.factors.consistency.toFixed(1)}%</span>
                  </div>
                  <div className="h-2 bg-border rounded-full overflow-hidden">
                    <div
                      className="h-full bg-blue-500 transition-all duration-300"
                      style={{ width: `${grade.factors.consistency}%` }}
                    />
                  </div>
                </div>

                <div>
                  <div className="mb-2 flex justify-between">
                    <span className="text-foreground-subtle">Qualidade</span>
                    <span className="font-medium">{grade.factors.quality_score.toFixed(1)}%</span>
                  </div>
                  <div className="h-2 bg-border rounded-full overflow-hidden">
                    <div
                      className="h-full bg-purple-500 transition-all duration-300"
                      style={{ width: `${grade.factors.quality_score}%` }}
                    />
                  </div>
                </div>
              </div>

              <div className="mt-4 p-4 bg-accent rounded-lg">
                <p className="text-sm text-foreground">{grade.explanation}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === 'growth' && (
        <div className="space-y-6">
          <h3 className="text-lg font-semibold text-foreground">{t('channelStats.growthHistory', 'Histórico de Crescimento')}</h3>
          <p className="text-sm text-foreground-subtle">
            Dados dos últimos 30 dias (snapshots diários). Inscritos e visualizações ao longo do tempo.
          </p>
          {loadingGrowth ? (
            <div className="flex justify-center py-8">
              <div className="size-6 animate-spin rounded-full border-2 border-brand border-t-transparent" />
            </div>
          ) : growthHistory.length === 0 ? (
            <div className="rounded-xl border border-border bg-surface-raised p-8 text-center">
              <p className="text-foreground-subtle">
                Ainda não há histórico de crescimento. Atualize o canal no Rastreador para gerar snapshots.
              </p>
            </div>
          ) : (
            <div className="rounded-xl border border-border bg-surface-raised overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-surface border-b border-border">
                    <tr>
                      <th className="px-4 py-3 text-left font-medium text-foreground-subtle">Data</th>
                      <th className="px-4 py-3 text-right font-medium text-foreground-subtle">Inscritos</th>
                      <th className="px-4 py-3 text-right font-medium text-foreground-subtle">{t('channelStats.views', 'Visualizações')}</th>
                      <th className="px-4 py-3 text-right font-medium text-foreground-subtle">{t('channelStats.videos', 'Vídeos')}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {[...growthHistory].reverse().map((entry) => (
                      <tr key={entry.date} className="hover:bg-accent/30">
                        <td className="px-4 py-2 text-foreground">
                          {new Date(entry.date).toLocaleDateString('pt-BR')}
                        </td>
                        <td className="px-4 py-2 text-right font-medium text-foreground">
                          {formatNumber(entry.sub_count)}
                        </td>
                        <td className="px-4 py-2 text-right font-medium text-foreground">
                          {formatNumber(entry.view_count)}
                        </td>
                        <td className="px-4 py-2 text-right text-foreground">
                          {entry.video_count != null ? formatNumber(entry.video_count) : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === 'similar' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-lg font-semibold text-foreground">Canais Similares</h3>
            <Button
              variant="outline"
              size="sm"
              onClick={async () => {
                if (!channelId) return
                setSimilarError(null)
                try {
                  const similar = await getSimilarChannels(channelId)
                  setSimilarChannels(similar.map(ch => ({
                    id: ch.channel_id,
                    user_id: '',
                    title: ch.title,
                    thumbnail_url: ch.thumbnail_url,
                    sub_count: ch.sub_count,
                    view_count: ch.view_count,
                    video_count: ch.video_count,
                    category: ch.category,
                    custom_url: '',
                    avg_views_baseline: 0,
                    subscribers_gained_7d: 0,
                    views_gained_7d: 0,
                    last_updated: new Date().toISOString(),
                    estimated_earnings_min_usd: 0,
                    estimated_earnings_max_usd: 0,
                    grade: ch.grade,
                    global_rank: ch.global_rank,
                    category_rank: ch.category_rank || undefined,
                    country_rank: ch.country_rank || undefined,
                    estimated_monthly_earnings: ch.estimated_monthly_earnings,
                    created_at: ch.created_at,
                  } as ChannelStats)))
                } catch (e) {
                  setSimilarError((e as Error).message)
                }
              }}
            >
              Recarregar
            </Button>
          </div>
          <p className="text-sm text-foreground-subtle">
            Canais no mesmo nicho e tamanho próximo (fonte: backend).
          </p>
          {similarError && (
            <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/30 p-4 text-sm text-red-700 dark:text-red-300">
              {similarError}
            </div>
          )}
          {similarChannels.length > 0 ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {similarChannels.map(similar => (
                <div key={similar.id} className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
                  <div className="flex items-center gap-3">
                    {similar.thumbnail_url ? (
                      <img
                        src={similar.thumbnail_url}
                        alt={similar.title || ''}
                        className="size-12 rounded-full object-cover"
                      />
                    ) : (
                      <div className="size-12 shrink-0 rounded-full bg-muted" aria-hidden />
                    )}
                    <div className="flex-1 min-w-0">
                      <h4 className="font-medium text-foreground truncate">{similar.title}</h4>
                      <p className="text-sm text-foreground-subtle">
                        {formatNumber(similar.sub_count)} inscritos · {formatNumber(similar.view_count)} views
                      </p>
                    </div>
                    {similar.grade && (
                      <div className={`text-sm font-bold ${getGradeColor(similar.grade)}`}>
                        {similar.grade}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ) : !similarError ? (
            <div className="rounded-xl border border-border bg-surface-raised py-8 text-center">
              <p className="text-foreground-subtle">{t('channelStats.noSimilarChannel', 'Nenhum canal similar encontrado (mesmo nicho no rastreador).')}</p>
            </div>
          ) : null}
        </div>
      )}

      {activeTab === 'compare' && (
        <div className="space-y-6">
          <h3 className="text-lg font-semibold text-foreground">Comparar com Outro Canal</h3>
          <p className="text-sm text-foreground-subtle">
            Selecione um canal que você rastreia para comparar métricas e nota lado a lado (fonte: backend).
          </p>
          <div className="flex flex-wrap items-end gap-4">
            <div className="min-w-[200px]">
              <label className="mb-1 block text-sm font-medium text-foreground">Segundo canal</label>
              <select
                value={compareChannelId ?? ''}
                onChange={(e) => {
                  setCompareChannelId(e.target.value || null)
                  setCompareResult(null)
                }}
                className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
              >
                <option value="">— Escolher —</option>
                {channelList.filter((ch) => ch.id !== channelId).map((ch) => (
                  <option key={ch.id} value={ch.id}>
                    {ch.title ?? ch.id}
                  </option>
                ))}
              </select>
            </div>
            <Button
              disabled={!compareChannelId || loadingCompare}
              onClick={async () => {
                if (!channelId || !compareChannelId) return
                setLoadingCompare(true)
                setCompareResult(null)
                try {
                  const result = await compareChannels(channelId, compareChannelId)
                  setCompareResult(result)
                } catch (e) {
                  toast.error(t('channelStats.compareError', 'Erro ao comparar'), { description: (e as Error).message })
                } finally {
                  setLoadingCompare(false)
                }
              }}
            >
              {loadingCompare ? 'Comparando…' : 'Comparar'}
            </Button>
          </div>
          {compareResult && (
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div className="rounded-xl border border-border bg-surface-raised p-6 transition-all duration-300 hover:shadow-md hover:border-brand/20">
                <h4 className="font-semibold text-foreground mb-3">{compareResult.channel1.title}</h4>
                <div className="space-y-2 text-sm">
                  <p><span className="text-foreground-subtle">Inscritos:</span> {formatNumber(compareResult.channel1.sub_count)}</p>
                  <p><span className="text-foreground-subtle">Views:</span> {formatNumber(compareResult.channel1.view_count)}</p>
                  <p><span className="text-foreground-subtle">Nota:</span> <span className={getGradeColor(compareResult.channel1.grade)}>{compareResult.channel1.grade}</span></p>
                </div>
              </div>
              <div className="rounded-xl border border-border bg-surface-raised p-6 transition-all duration-300 hover:shadow-md hover:border-brand/20">
                <h4 className="font-semibold text-foreground mb-3">{compareResult.channel2.title}</h4>
                <div className="space-y-2 text-sm">
                  <p><span className="text-foreground-subtle">Inscritos:</span> {formatNumber(compareResult.channel2.sub_count)}</p>
                  <p><span className="text-foreground-subtle">Views:</span> {formatNumber(compareResult.channel2.view_count)}</p>
                  <p><span className="text-foreground-subtle">Nota:</span> <span className={getGradeColor(compareResult.channel2.grade)}>{compareResult.channel2.grade}</span></p>
                </div>
              </div>
            </div>
          )}
          {compareResult && (
            <div className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
              <h4 className="font-medium text-foreground mb-2">{t('channelStats.comparisonResult', 'Resultado da comparação')}</h4>
              <ul className="text-sm space-y-1">
                <li>
                  <span className="text-foreground-subtle">Mais inscritos:</span>{' '}
                  <span className="font-medium text-foreground">
                    {compareResult.comparison.winner_subscribers === channelId
                      ? compareResult.channel1.title
                      : compareResult.channel2.title}
                  </span>
                </li>
                <li>
                  <span className="text-foreground-subtle">{t('channelStats.moreViews', 'Mais visualizações:')}</span>{' '}
                  <span className="font-medium text-foreground">
                    {compareResult.comparison.winner_views === channelId
                      ? compareResult.channel1.title
                      : compareResult.channel2.title}
                  </span>
                </li>
                <li>
                  <span className="text-foreground-subtle">Melhor nota:</span>{' '}
                  <span className="font-medium text-foreground">
                    {compareResult.comparison.winner_grade === channelId
                      ? compareResult.channel1.title
                      : compareResult.channel2.title}
                  </span>
                </li>
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
