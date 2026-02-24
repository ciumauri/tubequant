'use client'

import { useState, useRef, useEffect } from 'react'
import { usePathname } from 'next/navigation'
import {
  User,
  LogOut,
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
  Settings,
  HelpCircle,
  Shield,
  RefreshCw,
  Rocket,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { PAGE_TITLES, PATH_TO_PAGE, type PageId } from './navigation-context'
import { useAuth } from '@/lib/contexts/auth-context'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { NotificationBell } from './notification-bell'
import { ThemeToggle } from '@/components/theme-toggle'
import { LocaleSwitcher } from '@/components/dashboard/locale-switcher'

const PAGE_ICONS: Record<PageId, LucideIcon> = {
  dashboard: LayoutDashboard,
  videos: Flame,
  'starter-wizard': Zap,
  'my-launch': Rocket,
  niches: Compass,
  'content-plans': Target,
  'gerador-conteudo': Sparkles,
  'explorar-nichos': Compass,
  'rastreador-canais': Radio,
  'banco-titulos': BookOpen,
  'channel-discovery': Search,
  ranking: Trophy,
  'channel-stats': TrendingUp,
  insights: BarChart3,
  'earnings-estimator': DollarSign,
  'admin-scrapers': RefreshCw,
  'admin-users': Shield,
  ajuda: HelpCircle,
  configuracoes: Settings,
  'llm-configs': Settings,
}

export function DashboardHeader() {
  useLocale()
  const [profileOpen, setProfileOpen] = useState(false)
  const profileRef = useRef<HTMLDivElement>(null)
  const pathname = usePathname()
  const { user, logout } = useAuth()
  const effectivePage: PageId =
    pathname?.startsWith('/dashboard/channel/')
      ? 'channel-stats'
      : (pathname && PATH_TO_PAGE[pathname]) || 'dashboard'
  const pageInfo = PAGE_TITLES[effectivePage]
  const title = t(`nav.pages.${effectivePage}.title`, pageInfo.title)
  const subtitle = t(`nav.pages.${effectivePage}.subtitle`, pageInfo.subtitle)
  const Icon = PAGE_ICONS[effectivePage]

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (profileRef.current && !profileRef.current.contains(e.target as Node)) {
        setProfileOpen(false)
      }
    }
    if (profileOpen) document.addEventListener('click', handleClickOutside)
    return () => document.removeEventListener('click', handleClickOutside)
  }, [profileOpen])

  return (
    <header
      data-slot="header"
      className="sticky top-0 z-20 flex h-auto min-h-16 shrink-0 items-center justify-between gap-2 border-b border-border bg-surface px-3 py-3 sm:px-4 md:px-6"
    >
      <div data-slot="header-left" className="flex min-w-0 flex-1 items-center gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-glow text-brand">
          <Icon className="size-5" />
        </div>
        <div className="min-w-0">
          <h1 className="truncate text-base font-semibold text-foreground sm:text-lg" title={title}>
            {title}
          </h1>
          <p className="truncate text-xs text-foreground-subtle" title={subtitle}>
            {subtitle}
          </p>
        </div>
      </div>

      <div data-slot="header-right" className="flex shrink-0 items-center gap-2 sm:gap-3">
        <LocaleSwitcher />
        <ThemeToggle />
        <NotificationBell />

        <div data-slot="profile-dropdown" className="relative" ref={profileRef}>
          <button
            type="button"
            onClick={() => setProfileOpen(!profileOpen)}
            aria-label={t('common.profileMenu', 'Menu do perfil')}
            aria-expanded={profileOpen}
            className="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-overlay text-foreground-subtle transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <User className="size-4" />
          </button>
          {profileOpen && (
            <div
              className="absolute right-0 top-full z-10 mt-2 w-56 rounded-xl border border-border bg-surface-raised py-1.5 shadow-2xl"
              role="menu"
            >
              {user?.email && (
                <div className="border-b border-border px-4 py-2.5">
                  <p className="truncate text-sm font-medium text-foreground">{user.email}</p>
                </div>
              )}
              <button
                type="button"
                onClick={() => {
                  setProfileOpen(false)
                  logout()
                }}
                className="flex w-full items-center gap-2 px-4 py-2.5 text-sm text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                role="menuitem"
              >
                <LogOut className="size-4 shrink-0" />
                {t('common.logout', 'Sair')}
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
