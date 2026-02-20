'use client'

import { useState } from 'react'

import {
  LayoutDashboard,
  Compass,
  Radio,
  Settings,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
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
  RefreshCw,
  Flame,
  Shield,
  Sparkles,
} from 'lucide-react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { cn } from '@/lib/utils'
import { useSidebar } from './sidebar-context'
import { useAuth } from '@/lib/contexts/auth-context'
import type { PageId } from './navigation-context'

const navGroups = [
  {
    label: 'TubeQuant Starter',
    items: [
      { label: 'Starter AI', icon: Zap, page: 'starter-wizard' as const },
      { label: 'Explorador de Nichos', icon: Compass, page: 'niches' as const },
      { label: 'Vídeos em alta', icon: Flame, page: 'videos' as const },
      { label: 'Planos de Conteúdo', icon: Target, page: 'content-plans' as const },
    ]
  },
  {
    label: 'TubeQuant Pro',
    items: [
      { label: 'Dashboard', icon: LayoutDashboard, page: 'dashboard' as const },
      { label: 'Descoberta de Canais', icon: Search, page: 'channel-discovery' as const },
      { label: 'Rastreador de Canais', icon: Radio, page: 'rastreador-canais' as const },
      { label: 'Ranking', icon: Trophy, page: 'ranking' as const },
      { label: 'Explorar Nichos', icon: Compass, page: 'explorar-nichos' as const },
      { label: 'Banco de Títulos', icon: BookOpen, page: 'banco-titulos' as const },
      { label: 'Estatísticas', icon: TrendingUp, page: 'channel-stats' as const },
      { label: 'Insights', icon: BarChart3, page: 'insights' as const },
      { label: 'Earnings Estimator', icon: DollarSign, page: 'earnings-estimator' as const },
      { label: 'Gerador de Conteúdo', icon: Sparkles, page: 'gerador-conteudo' as const },
    ]
  },
  {
    label: 'Configurações',
    items: [
      { label: 'Configurações Gerais', icon: Settings, page: 'configuracoes' as const },
    ]
  },
  {
    label: 'Suporte',
    items: [
      { label: 'Ajuda', icon: HelpCircle, page: 'ajuda' as const },
    ]
  },
]

const adminNavGroup = {
  label: 'Admin',
  items: [
    { label: 'Usuários', icon: Shield, page: 'admin-users' as const },
    { label: 'Scrapers', icon: RefreshCw, page: 'admin-scrapers' as const },
  ]
}

export function Sidebar() {
  const { collapsed, mobileOpen, mounted, toggle, closeMobile } = useSidebar()
  const { user } = useAuth()
  const isAdmin = user?.role === 'ADMIN'
  const navGroupsToShow = [...navGroups, ...(isAdmin ? [adminNavGroup] : [])]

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
        <SidebarContent navGroups={navGroupsToShow} collapsed={mounted ? collapsed : false} toggle={toggle} showClose={false} />
      </aside>

      <aside
        data-slot="sidebar-mobile"
        className={cn(
          'fixed left-0 top-0 z-50 flex h-screen w-[260px] flex-col border-r border-sidebar-border bg-sidebar transition-transform duration-300 md:hidden',
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <SidebarContent navGroups={navGroupsToShow} collapsed={false} toggle={toggle} showClose onClose={closeMobile} />
      </aside>
    </>
  )
}

const PAGE_ROUTES: Record<PageId, string> = {
  dashboard: '/dashboard',
  videos: '/dashboard/videos',
  'starter-wizard': '/dashboard/starter-wizard',
  niches: '/dashboard/niches',
  'content-plans': '/dashboard/content-plans',
  'gerador-conteudo': '/dashboard/gerador-conteudo',
  'explorar-nichos': '/dashboard/explorar-nichos',
  'rastreador-canais': '/dashboard/rastreador-canais',
  'banco-titulos': '/dashboard/banco-titulos',
  'channel-discovery': '/dashboard/channel-discovery',
  ranking: '/dashboard/ranking',
  'channel-stats': '/dashboard/estatisticas',
  insights: '/dashboard/insights',
  'earnings-estimator': '/dashboard/earnings-estimator',
  ajuda: '/dashboard/ajuda',
  'admin-scrapers': '/dashboard/admin-scrapers',
  'admin-users': '/dashboard/admin-users',
  configuracoes: '/dashboard/configuracoes',
  'llm-configs': '/dashboard/configuracoes',
}

type NavGroup = { label: string; items: { label: string; icon: typeof Zap; page: PageId }[] }

function SidebarContent({
  navGroups,
  collapsed,
  toggle,
  showClose,
  onClose,
}: {
  navGroups: NavGroup[]
  collapsed: boolean
  toggle: () => void
  showClose: boolean
  onClose?: () => void
}) {
  const pathname = usePathname()
  const { closeMobile } = useSidebar()
  const isOnChannelPage = pathname?.startsWith('/dashboard/channel/')
  
  // Estado para controlar quais grupos estão expandidos
  const [expandedGroups, setExpandedGroups] = useState<string[]>(['TubeQuant Starter', 'TubeQuant Pro'])
  
  const toggleGroup = (groupLabel: string) => {
    setExpandedGroups(prev => 
      prev.includes(groupLabel) 
        ? prev.filter(g => g !== groupLabel)
        : [...prev, groupLabel]
    )
  }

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

      <nav data-slot="sidebar-nav" className="flex flex-1 flex-col gap-1 px-3 py-4 overflow-y-auto scrollbar-thin scrollbar-thumb-gray-300 dark:scrollbar-thumb-gray-600 scrollbar-track-transparent hover:scrollbar-thumb-gray-400 dark:hover:scrollbar-thumb-gray-500">
        {navGroups.map((group) => {
          const isExpanded = expandedGroups.includes(group.label)
          
          return (
            <div key={group.label} className="space-y-1">
              {/* Header do grupo - só mostra se não estiver colapsado */}
              {!collapsed && (
                <button
                  type="button"
                  onClick={() => toggleGroup(group.label)}
                  className={cn(
                    'flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-all duration-200',
                    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
                    'hover:bg-accent hover:text-foreground',
                    'text-muted-foreground'
                  )}
                >
                  <span className="text-xs font-semibold uppercase tracking-wider opacity-70">
                    {group.label}
                  </span>
                  {isExpanded ? (
                    <ChevronUp className="size-4" />
                  ) : (
                    <ChevronDown className="size-4" />
                  )}
                </button>
              )}
              
              {/* Items do grupo */}
              <div className={cn(
                'space-y-0.5',
                !collapsed && isExpanded && 'px-2'
              )}>
                {group.items.map((item) => {
                  const route = PAGE_ROUTES[item.page]
                  const isActive = isOnChannelPage
                    ? item.page === 'channel-stats'
                    : pathname === route
                  
                  // Se não estiver colapsado e o grupo não estiver expandido, não mostra os itens
                  if (!collapsed && !isExpanded) return null
                  
                  return (
                    <Link
                      key={item.page}
                      href={route}
                      data-slot="sidebar-nav-item"
                      data-active={isActive ? '' : undefined}
                      onClick={() => closeMobile()}
                      className={cn(
                        'group flex items-center gap-3 rounded-lg px-3 py-1.5 text-sm font-medium transition-all duration-200 text-left',
                        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
                        'hover:translate-x-0.5',
                        isActive
                          ? 'bg-accent text-foreground shadow-sm'
                          : 'text-muted-foreground hover:bg-accent hover:text-foreground',
                        collapsed && 'justify-center px-2'
                      )}
                      aria-current={isActive ? 'page' : undefined}
                      title={collapsed ? item.label : undefined}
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
              </div>
            </div>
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
