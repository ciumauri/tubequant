'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { AdminUsersPage } from '@/components/dashboard/admin-users-page'

/**
 * Rota dedicada /dashboard/admin-users — mesmo conteúdo que o item Admin no shell
 * (lista com trial, pagamentos e último pago).
 */
export default function AdminUsersRoutePage() {
  const { user, isLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!isLoading && !user) router.replace('/login')
    if (!isLoading && user && user.role !== 'ADMIN') router.replace('/dashboard')
  }, [user, isLoading, router])

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    )
  }

  if (!user || user.role !== 'ADMIN') return null

  return (
    <DashboardShell>
      <AdminUsersPage />
    </DashboardShell>
  )
}
