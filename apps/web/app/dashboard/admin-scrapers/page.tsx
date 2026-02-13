'use client'

import { useRouter } from 'next/navigation'
import { useEffect } from 'react'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { AdminScrapersPage } from '@/components/dashboard/admin-scrapers-page'

export default function AdminScrapersRoutePage() {
  const { user, isLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace('/login')
      return
    }
    if (!isLoading && user && user.role !== 'ADMIN') {
      router.replace('/dashboard')
    }
  }, [user, isLoading, router])

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    )
  }

  if (!user || user.role !== 'ADMIN') {
    return null
  }

  return (
    <DashboardShell>
      <AdminScrapersPage />
    </DashboardShell>
  )
}
