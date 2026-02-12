'use client'

import {
  LayoutDashboard,
  Compass,
  Radio,
  Settings,
  ChevronLeft,
  ChevronRight,
  Zap,
  X,
  Search,
  BookOpen,
  BarChart3,
  Trophy,
  TrendingUp,
  DollarSign,
  Database,
  HelpCircle,
  Target,
} from 'lucide-react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { cn } from '@/lib/utils'
import { useSidebar } from './sidebar-context'
import type { PageId } from './navigation-context'

const navItems: { label: string; icon: typeof LayoutDashboard; page: PageId }[] = [
  { label: 'Dashboard', icon: LayoutDashboard, page: 'dashboard' },
  { label: 'Starter AI', icon: Zap, page: 'starter-wizard' },
  { label: 'Explorador de Nichos', icon: Compass, page: 'niches' },
  { label: 'Planos de Conteúdo', icon: Target, page: 'content-plans' },
  { label: 'Explorar Nichos', icon: Compass, page: 'explorar-nichos' },
  { label: 'Rastreador de Canais', icon: Radio, page: 'rastreador-canais' },
  { label: 'Banco de Títulos', icon: BookOpen, page: 'banco-titulos' },
  { label: 'Descoberta de Canais', icon: Search, page: 'channel-discovery' },
  { label: 'Ranking', icon: Trophy, page: 'ranking' },
  { label: 'Estatísticas', icon: TrendingUp, page: 'channel-stats' },
  { label: 'Insights', icon: BarChart3, page: 'insights' },
  { label: 'Earnings Estimator', icon: DollarSign, page: 'earnings-estimator' },
  { label: 'Hybrid Data Config', icon: Database, page: 'hybrid-data-config' },
  { label: 'Ajuda', icon: HelpCircle, page: 'ajuda' },
  { label: 'Configurações', icon: Settings, page: 'configuracoes' },
]

export function Sidebar() {
  const { collapsed, mobileOpen, mounted, toggle, closeMobile } = useSidebar()

  return (
    <>
      {mobileOpen && (
        <div
          data-slot="sidebar-overlay"
          className="fixed inset-0 z-40 bg-black/60 md:hidden"
          onClick={closeMobile}
          onKeyDown={(e) => e.key === 'Escape' && closeMobile()}
          role="presentation"
        />
      )}

      <aside
        data-slot="sidebar"
        className={cn(
          'fixed left-0 top-0 z-50 flex h-screen flex-col border-r border-sidebar-border bg-sidebar transition-all duration-300',
          'max-md:hidden',
          mounted ? (collapsed ? 'w-[68px]' : 'w-[240px]') : 'w-[240px]'
        )}
      >
        <SidebarContent collapsed={mounted ? collapsed : false} toggle={toggle} showClose={false} />
      </aside>

      <aside
        data-slot="sidebar-mobile"
        className={cn(
          'fixed left-0 top-0 z-50 flex h-screen w-[260px] flex-col border-r border-sidebar-border bg-sidebar transition-transform duration-300 md:hidden',
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <SidebarContent collapsed={false} toggle={toggle} showClose onClose={closeMobile} />
      </aside>
    </>
  )
}

const PAGE_ROUTES: Record<PageId, string> = {
  dashboard: '/dashboard',
  'explorar-nichos': '/dashboard/explorar-nichos',
  'rastreador-canais': '/dashboard/rastreador-canais',
  'banco-titulos': '/dashboard/banco-titulos',
  'channel-discovery': '/dashboard/channel-discovery',
  ranking: '/dashboard/ranking',
  'channel-stats': '/dashboard/estatisticas',
  insights: '/dashboard/insights',
  'earnings-estimator': '/dashboard/earnings-estimator',
  'hybrid-data-config': '/dashboard/hybrid-data-config',
  ajuda: '/dashboard/ajuda',
  configuracoes: '/dashboard/configuracoes',
}

function SidebarContent({
  collapsed,
  toggle,
  showClose,
  onClose,
}: {
  collapsed: boolean
  toggle: () => void
  showClose: boolean
  onClose?: () => void
}) {
  const pathname = usePathname()
  const { closeMobile } = useSidebar()
  const isOnChannelPage = pathname?.startsWith('/dashboard/channel/')

  return (
    <>
      <div data-slot="sidebar-header" className="flex h-16 items-center justify-between gap-2 border-b border-sidebar-border px-4">
        <div className="flex items-center gap-2 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand">
            <Zap className="size-4 text-brand-foreground" />
          </div>
          {!collapsed && (
            <span className="whitespace-nowrap text-lg font-bold tracking-tight text-foreground">
              TubeQuant
            </span>
          )}
        </div>
        {showClose && onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar menu"
            className="rounded-lg p-1.5 text-muted-foreground hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X className="size-4" />
          </button>
        )}
      </div>

      <nav data-slot="sidebar-nav" className="flex flex-1 flex-col gap-1 px-3 py-4">
        {navItems.map((item) => {
          const route = PAGE_ROUTES[item.page]
          const isActive = isOnChannelPage
            ? item.page === 'channel-stats'
            : pathname === route
          return (
            <Link
              key={item.page}
              href={route}
              data-slot="sidebar-nav-item"
              data-active={isActive ? '' : undefined}
              onClick={() => closeMobile()}
              className={cn(
                'group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-200 text-left',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
                'hover:translate-x-0.5',
                isActive
                  ? 'bg-accent text-foreground shadow-sm'
                  : 'text-muted-foreground hover:bg-accent hover:text-foreground'
              )}
              aria-current={isActive ? 'page' : undefined}
            >
              <item.icon
                className={cn(
                  'size-[18px] shrink-0 transition-colors',
                  isActive ? 'text-brand' : 'text-muted-foreground group-hover:text-foreground'
                )}
              />
              {!collapsed && <span>{item.label}</span>}
            </Link>
          )
        })}
      </nav>

      {!showClose && (
        <div data-slot="sidebar-footer" className="border-t border-sidebar-border px-3 py-3">
          <button
            type="button"
            onClick={toggle}
            aria-label={collapsed ? 'Expandir sidebar' : 'Recolher sidebar'}
            className="flex w-full items-center justify-center rounded-lg p-2 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {collapsed ? <ChevronRight className="size-4" /> : <ChevronLeft className="size-4" />}
          </button>
        </div>
      )}
    </>
  )
}
