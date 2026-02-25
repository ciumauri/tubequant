'use client'

import { useState, useRef, useEffect } from 'react'
import { User, LogOut } from 'lucide-react'
import { useAuth } from '@/lib/contexts/auth-context'
import { t } from '@/lib/i18n/translate'
import { NotificationBell } from './notification-bell'
import { ThemeToggle } from '@/components/theme-toggle'
import { LocaleSwitcher } from '@/components/dashboard/locale-switcher'

export function DashboardHeaderActions() {
  const { user, logout } = useAuth()
  const [profileOpen, setProfileOpen] = useState(false)
  const profileRef = useRef<HTMLDivElement>(null)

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
    <div className="flex shrink-0 items-center gap-2 sm:gap-3">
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
  )
}
