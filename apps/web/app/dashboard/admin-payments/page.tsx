'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { AdminPaymentLedgerPage } from '@/components/dashboard/admin-payment-ledger-page'

export default function AdminPaymentsRoutePage() {
  const { user, isLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!isLoading && !user) router.replace('/login')
    if (!isLoading && user && user.role !== 'ADMIN') router.replace('/dashboard')
  }, [user, isLoading, router])

  if (isLoading || !user || user.role !== 'ADMIN') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    )
  }

  return (
    <DashboardShell>
      <AdminPaymentLedgerPage />
    </DashboardShell>
  )
}
