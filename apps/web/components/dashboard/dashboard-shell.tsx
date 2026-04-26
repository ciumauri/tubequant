'use client'

import type { ReactNode } from 'react'
import { useState, useEffect } from 'react'
import { usePathname, useSearchParams } from 'next/navigation'
import { Menu, RefreshCw } from 'lucide-react'
import { SidebarProvider, useSidebar } from '@/components/dashboard/sidebar-context'
import { NavigationProvider, useNavigation, PATH_TO_PAGE, type PageId } from '@/components/dashboard/navigation-context'
import { NotificationProvider } from '@/components/dashboard/notification-context'
import { useOutlierNotifications } from '@/components/dashboard/use-outlier-notifications'
import { Sidebar } from '@/components/dashboard/sidebar'
import { DashboardHeader } from '@/components/dashboard/dashboard-header'
import { DashboardHeaderActions } from '@/components/dashboard/dashboard-header-actions'
import { SummaryCards } from '@/components/dashboard/summary-cards'
import { OutlierTable } from '@/components/dashboard/outlier-table'
import { DashboardMarketPulse } from '@/components/dashboard/dashboard-market-pulse'
import { refreshDashboard } from '@/lib/api/dashboard'
import { toast } from '@/lib/utils/toast'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'
import { ExplorarNichos } from '@/components/dashboard/explorar-nichos'
import { RastreadorCanais } from '@/components/dashboard/rastreador-canais'
import { Configuracoes } from '@/components/dashboard/configuracoes'
import { InsightsDashboard } from '@/components/dashboard/insights-dashboard'
import { BancoTitulos } from '@/components/dashboard/banco-titulos'
import { ChannelDiscovery } from '@/components/dashboard/channel-discovery'
import { RankingPage } from '@/components/dashboard/ranking-page'
import { ChannelStatsPage } from '@/components/dashboard/channel-stats-page'
import { EarningsEstimatorPage } from '@/components/dashboard/earnings-estimator'
import { AjudaPage } from '@/components/dashboard/ajuda-page'
import { StarterWizard } from '@/components/dashboard/starter-wizard'
import { NicheExplorer } from '@/components/dashboard/niche-explorer'
import { ContentPlans } from '@/components/dashboard/content-plans'
import { LLMContentPanel } from '@/components/dashboard/llm/llm-content-panel'
import { KitViralDashboard } from '@/components/dashboard/kit-viral-dashboard'
import { MusicStudioDashboard } from '@/components/dashboard/music-studio-dashboard'
import { KeywordAnalyzer } from '@/components/dashboard/keyword-analyzer'
import { AdminScrapersPage } from '@/components/dashboard/admin-scrapers-page'
import { AdminUsersPage } from '@/components/dashboard/admin-users-page'
import { LLMConfigs } from '@/components/dashboard/llm-configs'
import { Link } from '@/components/link'

function PageContent() {
  useLocale()
  const pathname = usePathname()
  const searchParams = useSearchParams()
  const { currentPage, navigateTo } = useNavigation()
  const [refreshTrigger, setRefreshTrigger] = useState(0)
  const [refreshing, setRefreshing] = useState(false)

  const pageFromUrl = pathname && (PATH_TO_PAGE[pathname] as PageId | undefined)
  const effectivePage = pageFromUrl || currentPage

  useEffect(() => {
    if (pageFromUrl && pageFromUrl !== currentPage) navigateTo(pageFromUrl)
  }, [pathname, pageFromUrl, currentPage, navigateTo])

  // Enable outlier notifications
  useOutlierNotifications({ checkInterval: 60000, enabled: true })

  const handleRefresh = async () => {
    setRefreshing(true)
    try {
      const res = await refreshDashboard()
      const desc = t('dashboard.refreshSuccessDescription', '')
        .replace('{{channels}}', String(res.channels_processed))
        .replace('{{videos}}', String(res.videos_updated))
        .replace('{{outliers}}', String(res.outliers_set))
      toast.success(t('dashboard.refreshSuccess', 'Dados atualizados'), { description: desc || undefined })
      setRefreshTrigger((t) => t + 1)
    } catch (e) {
      toast.error(e instanceof Error ? e.message : t('dashboard.refreshError', 'Erro ao atualizar dados'))
    } finally {
      setRefreshing(false)
    }
  }

  switch (effectivePage) {
    case 'dashboard':
      return (
        <div data-slot="dashboard-page" className="flex flex-col gap-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <button
              type="button"
              onClick={handleRefresh}
              disabled={refreshing}
              className="flex w-fit items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
            >
              <RefreshCw className={cn('size-4', refreshing && 'animate-spin')} />
              {refreshing ? t('dashboard.refreshing', 'Atualizando…') : t('dashboard.refreshButton', 'Atualizar dados')}
            </button>
          </div>
          <DashboardMarketPulse refreshTrigger={refreshTrigger} />
          <div className="space-y-3">
            <div>
              <h2 className="text-base font-semibold text-foreground">
                {t('dashboard.yourChannelsSection', 'Os seus canais')}
              </h2>
              <p className="text-sm text-muted-foreground">
                {t('dashboard.yourChannelsSectionHint', 'Resumo e outliers dos canais que acompanha no rastreador.')}
              </p>
            </div>
            <SummaryCards refreshTrigger={refreshTrigger} />
          </div>
          <OutlierTable refreshTrigger={refreshTrigger} />
        </div>
      )
    case 'starter-wizard':
      return <StarterWizard />
    case 'niches':
    case 'videos':
      return <NicheExplorer />
    case 'content-plans':
      return <ContentPlans />
    case 'keyword-analyzer':
      return <KeywordAnalyzer />
    case 'content-generator': {
      const initialTitle = searchParams?.get('title') ?? undefined
      const initialChannel = searchParams?.get('channel') ?? undefined
      const initialHookStyle = searchParams?.get('hook_style') ?? undefined
      return (
        <div className="space-y-6">
          <LLMContentPanel
            compact={false}
            initialTitle={initialTitle}
            initialChannel={initialChannel}
            initialHookStyle={initialHookStyle as import('@/lib/hook-templates').HookStyle | undefined}
            onContentGenerated={(type) => {
              const key = type === 'script' ? 'dashboard.scriptGenerated' : type === 'titles' ? 'dashboard.titlesGenerated' : 'dashboard.ideasGenerated'
              toast.success(t(key, type === 'script' ? 'Script gerado com sucesso!' : type === 'titles' ? 'Títulos gerados com sucesso!' : 'Ideias geradas com sucesso!'))
            }}
          />
        </div>
      )
    }
    case 'kit-viral':
      return <KitViralDashboard />
    case 'music-studio':
      return <MusicStudioDashboard />
    case 'explore-niches':
      return <ExplorarNichos />
    case 'channel-tracker':
      return <RastreadorCanais />
    case 'title-bank':
      return <BancoTitulos />
    case 'channel-discovery':
      return <ChannelDiscovery />
    case 'ranking':
      return <RankingPage />
    case 'channel-stats':
      return <ChannelStatsPage />
    case 'insights':
      return <InsightsDashboard />
    case 'earnings-estimator':
      return <EarningsEstimatorPage />
    case 'help':
      return <AjudaPage />
    case 'settings':
      return <Configuracoes />
    case 'llm-configs':
      return <LLMConfigs />
    case 'admin-scrapers':
      return <AdminScrapersPage />
    case 'admin-users':
      return <AdminUsersPage />
    default:
      return null
  }
}

function InnerShell({ content }: { content?: ReactNode }) {
  const { collapsed, mounted, toggleMobile } = useSidebar()
  const sidebarWidth = mounted ? (collapsed ? 68 : 280) : 280

  return (
    <div data-slot="dashboard-shell" className="flex min-h-screen w-full min-w-0 bg-surface">
      <Sidebar />
      <div
        data-slot="dashboard-main"
        className="ml-0 flex min-w-0 flex-1 flex-col transition-all duration-300 md:ml-(--sidebar-width)"
        style={{ '--sidebar-width': `${sidebarWidth}px`, minWidth: 0 } as React.CSSProperties}
      >
        <div className="flex items-center justify-between border-b border-border bg-surface px-3 py-2 md:hidden">
          <button
            type="button"
            onClick={toggleMobile}
            aria-label={t('dashboard.openMenu', 'Abrir menu')}
            className="rounded-lg p-2 text-foreground-subtle hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Menu className="size-5" />
          </button>
          <DashboardHeaderActions />
        </div>
        <DashboardHeader />
        <main data-slot="dashboard-content" className="flex min-w-0 flex-1 flex-col p-2 sm:p-4 md:p-6">
          <div className="min-w-0 flex flex-1 flex-col overflow-x-auto w-full">
            {content ?? <PageContent />}
          </div>
        </main>
      </div>
    </div>
  )
}

export function DashboardShell({ children }: { children?: ReactNode }) {
  return (
    <NavigationProvider>
      <SidebarProvider>
        <NotificationProvider>
          <InnerShell content={children} />
        </NotificationProvider>
      </SidebarProvider>
    </NavigationProvider>
  )
}
