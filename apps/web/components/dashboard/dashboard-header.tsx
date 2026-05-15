'use client'

import { usePathname } from 'next/navigation'
import {
  LayoutDashboard,
  Flame,
  Zap,
  Compass,
  Target,
  Search,
  Radio,
  Trophy,
  BookOpen,
  TrendingUp,
  BarChart3,
  DollarSign,
  Sparkles,
  Package,
  Settings,
  HelpCircle,
  Shield,
  RefreshCw,
  Rocket,
  CreditCard,
  Film,
  ScanSearch,
  ScanLine,
  Wallet,
  Receipt,
  Globe,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { PAGE_TITLES, PATH_TO_PAGE, type PageId } from './navigation-context'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { DashboardHeaderActions } from '@/components/dashboard/dashboard-header-actions'

const PAGE_ICONS: Record<PageId, LucideIcon> = {
  dashboard: LayoutDashboard,
  videos: Flame,
  'starter-wizard': Zap,
  'my-launch': Rocket,
  'my-launches': Rocket,
  niches: Compass,
  'content-plans': Target,
  'content-generator': Sparkles,
  'kit-viral': Package,
  'music-studio': Package,
  'keyword-analyzer': BarChart3,
  'explore-niches': Compass,
  'channel-tracker': Radio,
  'title-bank': BookOpen,
  'channel-discovery': Search,
  'channel-modeling': ScanLine,
  ranking: Trophy,
  'channel-stats': TrendingUp,
  insights: BarChart3,
  'earnings-estimator': DollarSign,
  'admin-scrapers': RefreshCw,
  'admin-users': Shield,
  'admin-modules': LayoutDashboard,
  'admin-discovery': Globe,
  'admin-config': Film,
  'admin-gateways': Wallet,
  'admin-payments': Receipt,
  help: HelpCircle,
  settings: Settings,
  'llm-configs': Settings,
  billing: CreditCard,
  'seo-extractor': ScanSearch,
}

export function DashboardHeader() {
  useLocale()
  const pathname = usePathname()
  const effectivePage: PageId =
    pathname?.startsWith('/dashboard/channel/')
      ? 'channel-stats'
      : (pathname && PATH_TO_PAGE[pathname]) || 'dashboard'
  const pageInfo = PAGE_TITLES[effectivePage]
  const title = t(`nav.pages.${effectivePage}.title`, pageInfo?.title ?? '')
  const subtitle = t(`nav.pages.${effectivePage}.subtitle`, pageInfo?.subtitle ?? '')
  const Icon = PAGE_ICONS[effectivePage] ?? LayoutDashboard

  return (
    <header
      data-slot="header"
      className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-2 border-b border-border bg-surface px-3 sm:px-4 md:px-6 shadow-[0_1px_0_var(--neon-border)]"
    >
      <div data-slot="header-left" className="flex min-w-0 flex-1 items-center gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-glow text-brand">
          <Icon className="size-5" />
        </div>
        <div className="min-w-0 overflow-hidden">
          <h1 className="truncate text-base font-semibold leading-tight text-foreground sm:text-lg" title={title}>
            {title}
          </h1>
          <p className="truncate text-xs leading-tight text-foreground-subtle" title={subtitle}>
            {subtitle}
          </p>
        </div>
      </div>

      <div data-slot="header-right" className="hidden shrink-0 items-center gap-2 sm:gap-3 md:flex">
        <DashboardHeaderActions />
      </div>
    </header>
  )
}
