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
import { listChannels, type Channel } from '@/lib/api/channels'
import { Button } from '@/components/ui/button'
import { toast } from '@/lib/utils/toast'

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
  const params = useParams()
  const router = useRouter()
  const channelId = params.id as string

  const [channel, setChannel] = useState<ChannelStats | null>(null)
  const [grade, setGrade] = useState<ChannelGrade | null>(null)
  const [similarChannels, setSimilarChannels] = useState<ChannelStats[]>([])
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState<'overview' | 'growth' | 'similar' | 'compare'>('overview')

  useEffect(() => {
    const fetchChannelData = async () => {
      if (!channelId) return

      setLoading(true)
      try {
        // Buscar dados básicos do canal
        const channels = await listChannels()
        const channelData = channels.find(ch => ch.id === channelId)
        
        if (!channelData) {
          toast.error('Canal não encontrado')
          router.push('/dashboard/rastreador-canais')
          return
        }

        setChannel(channelData)

        // Buscar grade do canal
        try {
          const gradeData = await getChannelGrade(channelId)
          setGrade(gradeData)
        } catch (error) {
          console.warn('Não foi possível obter grade do canal:', error)
        }

        // Buscar canais similares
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
        } catch (error) {
          console.warn('Não foi possível obter canais similares:', error)
        }

      } catch (error) {
        toast.error('Erro ao carregar dados do canal', { description: (error as Error).message })
      } finally {
        setLoading(false)
      }
    }

    fetchChannelData()
  }, [channelId, router])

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

  if (loading) {
    return (
      <div className="flex min-h-[400px] items-center justify-center">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    )
  }

  if (!channel) {
    return (
      <div className="text-center py-8">
        <p className="text-foreground-subtle">Canal não encontrado</p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start gap-4">
        <img
          src={channel.thumbnail_url || ''}
          alt={channel.title || ''}
          className="size-20 rounded-full object-cover"
        />
        <div className="flex-1">
          <h1 className="text-2xl font-bold text-foreground">{channel.title}</h1>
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
      <div className="border-b border-border">
        <nav className="flex gap-6">
          {[
            { id: 'overview', label: 'Visão Geral', icon: BarChart3 },
            { id: 'growth', label: 'Crescimento', icon: TrendingUp },
            { id: 'similar', label: 'Canais Similares', icon: Users },
            { id: 'compare', label: 'Comparar', icon: Target },
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`flex items-center gap-2 border-b-2 pb-3 text-sm font-medium transition-colors ${
                activeTab === tab.id
                  ? 'border-brand text-foreground'
                  : 'border-transparent text-foreground-subtle hover:text-foreground'
              }`}
            >
              <tab.icon className="size-4" />
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Conteúdo das Abas */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Métricas Principais */}
          <div className="rounded-lg border border-border bg-surface p-6">
            <h3 className="text-lg font-semibold text-foreground mb-4">Métricas Principais</h3>
            
            <div className="space-y-4">
              <div className="flex justify-between items-center">
                <span className="text-foreground-subtle">Inscritos Totais</span>
                <span className="font-semibold text-foreground">{formatNumber(channel.sub_count)}</span>
              </div>
              
              <div className="flex justify-between items-center">
                <span className="text-foreground-subtle">Visualizações Totais</span>
                <span className="font-semibold text-foreground">{formatNumber(channel.view_count)}</span>
              </div>
              
              <div className="flex justify-between items-center">
                <span className="text-foreground-subtle">Média de Visualizações</span>
                <span className="font-semibold text-foreground">{formatNumber(channel.avg_views_baseline)}</span>
              </div>
              
              <div className="flex justify-between items-center">
                <span className="text-foreground-subtle">Data de Criação</span>
                <span className="font-semibold text-foreground">
                  {channel.created_at ? new Date(channel.created_at).toLocaleDateString('pt-BR') : '—'}
                </span>
              </div>
            </div>
          </div>

          {/* Crescimento Recente */}
          <div className="rounded-lg border border-border bg-surface p-6">
            <h3 className="text-lg font-semibold text-foreground mb-4">Crescimento Recente</h3>
            
            <div className="space-y-4">
              <div className="flex justify-between items-center">
                <div className="flex items-center gap-2">
                  <span className="text-foreground-subtle">Inscritos 7 dias</span>
                  {getGrowthIcon(channel.subscribers_gained_7d)}
                </div>
                <span className="font-semibold text-foreground">
                  {formatGrowth(channel.subscribers_gained_7d)}
                </span>
              </div>
              
              <div className="flex justify-between items-center">
                <div className="flex items-center gap-2">
                  <span className="text-foreground-subtle">Inscritos 30 dias</span>
                  {getGrowthIcon(channel.subscribers_gained_30d)}
                </div>
                <span className="font-semibold text-foreground">
                  {formatGrowth(channel.subscribers_gained_30d)}
                </span>
              </div>
              
              <div className="flex justify-between items-center">
                <div className="flex items-center gap-2">
                  <span className="text-foreground-subtle">Visualizações 7 dias</span>
                  {getGrowthIcon(channel.views_gained_7d)}
                </div>
                <span className="font-semibold text-foreground">
                  {formatGrowth(channel.views_gained_7d)}
                </span>
              </div>
              
              <div className="flex justify-between items-center">
                <div className="flex items-center gap-2">
                  <span className="text-foreground-subtle">Visualizações 30 dias</span>
                  {getGrowthIcon(channel.views_gained_30d)}
                </div>
                <span className="font-semibold text-foreground">
                  {formatGrowth(channel.views_gained_30d)}
                </span>
              </div>
            </div>
          </div>

          {/* Grade Detalhada */}
          {grade && (
            <div className="rounded-lg border border-border bg-surface p-6 lg:col-span-2">
              <h3 className="text-lg font-semibold text-foreground mb-4">Análise de Desempenho</h3>
              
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
                    <span className="text-foreground-subtle">Consistência</span>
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

      {activeTab === 'similar' && (
        <div className="space-y-4">
          <h3 className="text-lg font-semibold text-foreground">Canais Similares</h3>
          
          {similarChannels.length > 0 ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {similarChannels.map(similar => (
                <div key={similar.id} className="rounded-lg border border-border bg-surface p-4">
                  <div className="flex items-center gap-3">
                    <img
                      src={similar.thumbnail_url || ''}
                      alt={similar.title || ''}
                      className="size-12 rounded-full object-cover"
                    />
                    <div className="flex-1 min-w-0">
                      <h4 className="font-medium text-foreground truncate">{similar.title}</h4>
                      <p className="text-sm text-foreground-subtle">
                        {formatNumber(similar.sub_count)} inscritos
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
          ) : (
            <div className="text-center py-8">
              <p className="text-foreground-subtle">Nenhum canal similar encontrado</p>
            </div>
          )}
        </div>
      )}

      {activeTab === 'compare' && (
        <div className="space-y-4">
          <h3 className="text-lg font-semibold text-foreground">Comparar com Outro Canal</h3>
          <p className="text-foreground-subtle">
            Selecione outro canal para comparar métricas lado a lado
          </p>
          
          <div className="rounded-lg border border-border bg-surface p-6">
            <p className="text-center text-foreground-subtle">
              Funcionalidade de comparação em desenvolvimento...
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
