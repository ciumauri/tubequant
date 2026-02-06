'use client'

import { Menu } from 'lucide-react'
import { SidebarProvider, useSidebar } from './sidebar-context'
import { NavigationProvider, useNavigation } from './navigation-context'
import { Sidebar } from './sidebar'
import { DashboardHeader } from './dashboard-header'
import { SummaryCards } from './summary-cards'
import { OutlierTable } from './outlier-table'
import { ExplorarNichos } from './explorar-nichos'
import { RastreadorCanais } from './rastreador-canais'
import { Configuracoes } from './configuracoes'

function PageContent() {
  const { currentPage } = useNavigation()

  switch (currentPage) {
    case 'dashboard':
      return (
        <div data-slot="dashboard-page" className="flex flex-col gap-6">
          <SummaryCards />
          <OutlierTable />
        </div>
      )
    case 'explorar-nichos':
      return <ExplorarNichos />
    case 'rastreador-canais':
      return <RastreadorCanais />
    case 'configuracoes':
      return <Configuracoes />
    default:
      return null
  }
}

function InnerShell() {
  const { collapsed, mounted, toggleMobile } = useSidebar()
  const sidebarWidth = mounted ? (collapsed ? 68 : 240) : 240

  return (
    <div data-slot="dashboard-shell" className="flex min-h-screen bg-surface">
      <Sidebar />
      <div
        data-slot="dashboard-main"
        className="ml-0 flex flex-1 flex-col transition-all duration-300 md:ml-[var(--sidebar-width)]"
        style={{ '--sidebar-width': `${sidebarWidth}px` } as React.CSSProperties}
      >
        <div className="flex items-center md:hidden">
          <button
            type="button"
            onClick={toggleMobile}
            aria-label="Abrir menu"
            className="m-4 rounded-lg p-2 text-foreground-subtle hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Menu className="size-5" />
          </button>
        </div>
        <DashboardHeader />
        <main data-slot="dashboard-content" className="flex-1 p-4 md:p-6">
          <PageContent />
        </main>
      </div>
    </div>
  )
}

export function DashboardShell() {
  return (
    <NavigationProvider>
      <SidebarProvider>
        <InnerShell />
      </SidebarProvider>
    </NavigationProvider>
  )
}
