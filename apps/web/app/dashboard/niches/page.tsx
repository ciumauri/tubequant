'use client'

import { Suspense } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { useEffect } from 'react'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'

/** Redireciona para /dashboard/videos (rota unificada). Preserva launch_id e q da URL. */
function NichesPageContent() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const { user, isLoading } = useAuth()

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace('/login')
      return
    }
    if (!isLoading) {
      const params = new URLSearchParams()
      const launchId = searchParams.get('launch_id')
      const q = searchParams.get('q')
      if (launchId) params.set('launch_id', launchId)
      if (q) params.set('q', q)
      const qs = params.toString()
      router.replace(`/dashboard/videos${qs ? `?${qs}` : ''}`)
    }
  }, [user, isLoading, router, searchParams])

  return (
    <DashboardShell>
      <div className="flex min-h-[40vh] items-center justify-center">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    </DashboardShell>
  )
}

export default function NichesPage() {
  return (
    <Suspense fallback={
      <DashboardShell>
        <div className="flex min-h-[40vh] items-center justify-center">
          <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
        </div>
      </DashboardShell>
    }>
      <NichesPageContent />
    </Suspense>
  )
}
