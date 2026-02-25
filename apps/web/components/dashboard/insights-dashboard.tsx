'use client'

import { useState, useEffect, useCallback } from 'react'
import { TrendingUp, TrendingDown, Minus, BarChart3, PieChart, Award, Zap, Target } from 'lucide-react'
import { cn } from '@/lib/utils'
import { getInsights, getGrowthTimeline, getChannelComparison, type InsightsData, type TimelineData, type ChannelComparisonData } from '@/lib/api/dashboard'
import { toast } from '@/lib/utils/toast'
import { ContentTypeDistribution, CategoryBreakdownChart, GrowthTimelineChart, ChannelComparisonChart } from './charts'
import { InsightsDashboardSkeleton } from './skeletons'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

export function InsightsDashboard() {
  useLocale()
  const [insights, setInsights] = useState<InsightsData | null>(null)
  const [timelineData, setTimelineData] = useState<TimelineData[]>([])
  const [comparisonData, setComparisonData] = useState<ChannelComparisonData[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchInsights = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [insightsRes, timelineRes, comparisonRes] = await Promise.all([
        getInsights(),
        getGrowthTimeline(30),
        getChannelComparison(),
      ])
      setInsights(insightsRes)
      setTimelineData(timelineRes)
      setComparisonData(comparisonRes)
    } catch (e) {
      const msg = e instanceof Error ? e.message : t('pages.insights.loadError', 'Erro ao carregar insights')
      setError(msg)
      toast.error(t('pages.insights.loadError', 'Erro ao carregar insights'), { description: msg })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchInsights()
  }, [fetchInsights])

  const formatNumber = (n: number | null) => {
    if (n == null) return '-'
    if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`
    if (n >= 1000) return `${(n / 1000).toFixed(1)}K`
    return n.toLocaleString('pt-BR')
  }

  if (loading) {
    return <InsightsDashboardSkeleton />
  }

  if (error || !insights) {
    return (
      <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-center">
        <p className="text-sm text-destructive">{error || t('pages.insights.loadError', 'Erro ao carregar dados')}</p>
        <button
          onClick={fetchInsights}
          className="mt-2 text-xs font-medium text-brand hover:underline"
        >
          {t('pages.insights.tryAgain', 'Tentar novamente')}
        </button>
      </div>
    )
  }

  const totalPerformance = insights.performance_trends.improving + insights.performance_trends.stable + insights.performance_trends.declining

  return (
    <div data-slot="insights-dashboard" className="flex flex-col gap-6">
      {/* Overview Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          icon={Target}
          label={t('pages.insights.channelsTracked', 'Canais Rastreados')}
          value={insights.total_channels}
          color="primary"
        />
        <StatCard
          icon={BarChart3}
          label={t('pages.insights.totalVideos', 'Total de Vídeos')}
          value={formatNumber(insights.total_videos)}
          color="info"
        />
        <StatCard
          icon={Zap}
          label={t('pages.insights.outliersDetected', 'Outliers Detectados')}
          value={insights.total_outliers}
          color="warning"
        />
        <StatCard
          icon={TrendingUp}
          label={t('pages.insights.avgVph', 'VPH Médio')}
          value={formatNumber(insights.avg_vph)}
          color="success"
        />
      </div>

      {/* Top Performers */}
      <div className="grid gap-4 lg:grid-cols-2">
        {/* Top VPH */}
        <div className="rounded-xl border border-border bg-surface-raised p-5">
          <div className="flex items-center gap-2">
            <Award className="size-5 text-warning" />
            <h3 className="font-semibold text-foreground">{t('pages.insights.topVphChannel', 'Canal com Maior VPH')}</h3>
          </div>
          {insights.top_performing_channel ? (
            <div className="mt-4">
              <p className="text-sm font-medium text-foreground">
                {insights.top_performing_channel.title || t('pages.insights.noVphData', 'Canal sem título')}
              </p>
              <p className="mt-1 text-xs text-foreground-subtle">
                {formatNumber(insights.top_performing_channel.avg_vph)} {t('pages.insights.viewsPerHourAvg', 'views/hora em média')}
              </p>
            </div>
          ) : (
            <p className="mt-4 text-sm text-foreground-subtle">{t('pages.insights.noVphData', 'Nenhum canal com dados de VPH')}</p>
          )}
        </div>

        {/* Fastest Growing */}
        <div className="rounded-xl border border-border bg-surface-raised p-5">
          <div className="flex items-center gap-2">
            <TrendingUp className="size-5 text-success" />
            <h3 className="font-semibold text-foreground">{t('pages.insights.fastestGrowth', 'Maior Crescimento (7d)')}</h3>
          </div>
          {insights.fastest_growing_channel ? (
            <div className="mt-4">
              <p className="text-sm font-medium text-foreground">
                {insights.fastest_growing_channel.title || t('pages.insights.noVphData', 'Canal sem título')}
              </p>
              <div className="mt-1 flex gap-4 text-xs text-foreground-subtle">
                <span>+{formatNumber(insights.fastest_growing_channel.views_gained_7d)} views</span>
                <span>+{formatNumber(insights.fastest_growing_channel.subs_gained_7d)} inscritos</span>
              </div>
            </div>
          ) : (
            <p className="mt-4 text-sm text-foreground-subtle">{t('pages.insights.insufficientGrowthData', 'Dados de crescimento insuficientes')}</p>
          )}
        </div>
      </div>

      {/* Content Distribution */}
      <div className="rounded-xl border border-border bg-surface-raised p-5">
        <div className="flex items-center gap-2">
          <PieChart className="size-5 text-brand" />
          <h3 className="font-semibold text-foreground">{t('pages.insights.contentDistribution', 'Distribuição de Conteúdo')}</h3>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <div className="text-center">
            <p className="text-2xl font-bold text-foreground">{insights.content_distribution.shorts}</p>
            <p className="text-xs text-foreground-subtle">{t('pages.insights.shorts', 'Shorts')}</p>
          </div>
          <div className="text-center">
            <p className="text-2xl font-bold text-foreground">{insights.content_distribution.longs}</p>
            <p className="text-xs text-foreground-subtle">{t('pages.insights.longVideos', 'Vídeos Longos')}</p>
          </div>
          <div className="text-center">
            <p className="text-2xl font-bold text-brand">{insights.content_distribution.shorts_percentage}%</p>
            <p className="text-xs text-foreground-subtle">{t('pages.insights.pctShorts', '% Shorts')}</p>
          </div>
        </div>
      </div>

      {/* Performance Trends */}
      {totalPerformance > 0 && (
        <div className="rounded-xl border border-border bg-surface-raised p-5">
          <h3 className="font-semibold text-foreground">{t('pages.insights.performanceTrends', 'Tendências de Performance')}</h3>
          <p className="text-xs text-foreground-subtle mb-4">{t('pages.insights.trendDesc', 'Baseado em views ganhos nos últimos 7 dias')}</p>
          <div className="grid gap-3 sm:grid-cols-3">
            <TrendCard
              icon={TrendingUp}
              label={t('pages.insights.trendUp', 'Em Alta')}
              value={insights.performance_trends.improving}
              total={totalPerformance}
              color="success"
            />
            <TrendCard
              icon={Minus}
              label={t('pages.insights.trendStable', 'Estáveis')}
              value={insights.performance_trends.stable}
              total={totalPerformance}
              color="warning"
            />
            <TrendCard
              icon={TrendingDown}
              label={t('pages.insights.trendDown', 'Em Queda')}
              value={insights.performance_trends.declining}
              total={totalPerformance}
              color="destructive"
            />
          </div>
        </div>
      )}

      {/* Charts Section */}
      <div className="grid gap-4 lg:grid-cols-2">
        <ContentTypeDistribution
          shorts={insights.content_distribution.shorts}
          longs={insights.content_distribution.longs}
        />
        {insights.category_breakdown.length > 0 && (
          <CategoryBreakdownChart data={insights.category_breakdown} />
        )}
      </div>

      {/* Timeline Chart */}
      {timelineData.length > 0 && (
        <GrowthTimelineChart data={timelineData} />
      )}

      {/* Channel Comparison */}
      {comparisonData.length > 0 && (
        <ChannelComparisonChart
          data={comparisonData}
          metric="avg_vph"
          title={t('pages.insights.topChannelsByVph', 'Top Canais por VPH Médio')}
        />
      )}

      {/* Breakdown por Nicho */}
      {insights.category_breakdown.length > 0 && (
        <div className="rounded-xl border border-border bg-surface-raised p-5">
          <h3 className="font-semibold text-foreground">{t('pages.insights.breakdownByNiche', 'Breakdown por Nicho')}</h3>
          <div className="mt-4 space-y-3">
            {insights.category_breakdown.map((cat) => (
              <div key={cat.category} className="flex items-center justify-between">
                <span className="text-sm text-foreground">{cat.category}</span>
                <div className="flex gap-4 text-xs text-foreground-subtle">
                  <span>{cat.total_channels} canais</span>
                  <span>{formatNumber(cat.total_videos)} {t('pages.insights.videosWord', 'vídeos')}</span>
                  <span className="text-brand">{formatNumber(cat.avg_vph)} VPH</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

interface StatCardProps {
  icon: React.ComponentType<{ className?: string }>
  label: string
  value: string | number
  color: 'primary' | 'info' | 'warning' | 'success'
}

function StatCard({ icon: Icon, label, value, color }: StatCardProps) {
  const colorClasses = {
    primary: 'bg-primary-glow text-primary',
    info: 'bg-info/10 text-info',
    warning: 'bg-warning/10 text-warning',
    success: 'bg-success/10 text-success',
  }

  return (
    <div className="group rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-lg hover:border-brand/30 hover:-translate-y-0.5">
      <div className="flex items-center gap-3">
        <div className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-lg transition-transform duration-300 group-hover:scale-110', colorClasses[color])}>
          <Icon className="size-5" />
        </div>
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">{label}</p>
          <p className="text-2xl font-bold text-foreground transition-colors group-hover:text-brand">{value}</p>
        </div>
      </div>
    </div>
  )
}

interface TrendCardProps {
  icon: React.ComponentType<{ className?: string }>
  label: string
  value: number
  total: number
  color: 'success' | 'warning' | 'destructive'
}

function TrendCard({ icon: Icon, label, value, total, color }: TrendCardProps) {
  const colorClasses = {
    success: 'text-success bg-success/10 border-success/20',
    warning: 'text-warning bg-warning/10 border-warning/20',
    destructive: 'text-destructive bg-destructive/10 border-destructive/20',
  }

  const percentage = total > 0 ? Math.round((value / total) * 100) : 0

  return (
    <div className={cn('group rounded-lg p-4 border transition-all duration-300 hover:shadow-md hover:-translate-y-0.5', colorClasses[color])}>
      <div className="flex items-center gap-2">
        <Icon className="size-4 transition-transform group-hover:scale-110" />
        <span className="text-sm font-medium">{label}</span>
      </div>
      <p className="mt-2 text-2xl font-bold transition-colors group-hover:opacity-80">{value}</p>
      <p className="text-xs opacity-80">{percentage}% dos canais</p>
    </div>
  )
}
