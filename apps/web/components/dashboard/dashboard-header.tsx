'use client'

import { useState, useRef, useEffect } from 'react'
import { usePathname } from 'next/navigation'
import { ChevronDown, User, Check, LogOut } from 'lucide-react'
import { cn } from '@/lib/utils'
import { PAGE_TITLES, PATH_TO_PAGE, type PageId } from './navigation-context'
import { useAuth } from '@/lib/contexts/auth-context'
import { NotificationBell } from './notification-bell'
import { ThemeToggle } from '@/components/theme-toggle'

const niches = [
  'Tecnologia',
  'Finanças',
  'Educação',
  'Gaming',
  'Entretenimento',
  'Saúde & Fitness',
]

export function DashboardHeader() {
  const [nicheOpen, setNicheOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [selectedNiche, setSelectedNiche] = useState('Tecnologia')
  const profileRef = useRef<HTMLDivElement>(null)
  const pathname = usePathname()
  const { user, logout } = useAuth()
  const effectivePage: PageId =
    pathname?.startsWith('/dashboard/channel/')
      ? 'channel-stats'
      : (pathname && PATH_TO_PAGE[pathname]) || 'dashboard'
  const pageInfo = PAGE_TITLES[effectivePage]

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
      <div data-slot="header-left" className="min-w-0 flex-1">
        <h1 className="truncate text-base font-semibold text-foreground sm:text-lg" title={pageInfo.title}>
          {pageInfo.title}
        </h1>
        <p className="truncate text-xs text-foreground-subtle" title={pageInfo.subtitle}>
          {pageInfo.subtitle}
        </p>
      </div>

      <div data-slot="header-right" className="flex shrink-0 items-center gap-2 sm:gap-3">
        <ThemeToggle />
        
        <div data-slot="niche-selector" className="relative">
          <button
            type="button"
            onClick={() => setNicheOpen(!nicheOpen)}
            aria-label="Selecionar nicho"
            aria-expanded={nicheOpen}
            className="flex items-center gap-2 rounded-lg border border-border bg-surface-raised px-3 py-2 text-sm font-medium text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span className="h-2 w-2 rounded-full bg-brand" />
            <span className="hidden sm:inline">{selectedNiche}</span>
            <ChevronDown className={cn('size-4 text-foreground-subtle transition-transform', nicheOpen && 'rotate-180')} />
          </button>

          {nicheOpen && (
            <div
              data-slot="niche-dropdown"
              className="absolute right-0 top-full z-10 mt-2 w-52 rounded-xl border border-border bg-surface-raised p-1.5 shadow-2xl"
            >
              {niches.map((niche) => (
                <button
                  key={niche}
                  type="button"
                  onClick={() => {
                    setSelectedNiche(niche)
                    setNicheOpen(false)
                  }}
                  className={cn(
                    'flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors',
                    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                    niche === selectedNiche
                      ? 'bg-primary-glow text-brand'
                      : 'text-foreground hover:bg-accent'
                  )}
                >
                  {niche}
                  {niche === selectedNiche && <Check className="size-4" />}
                </button>
              ))}
            </div>
          )}
        </div>

        <NotificationBell />

        <div data-slot="profile-dropdown" className="relative" ref={profileRef}>
          <button
            type="button"
            onClick={() => setProfileOpen(!profileOpen)}
            aria-label="Menu do perfil"
            aria-expanded={profileOpen}
            className="flex h-9 w-9 items-center justify-center rounded-full bg-surface-overlay text-foreground-subtle transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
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
                Sair
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
