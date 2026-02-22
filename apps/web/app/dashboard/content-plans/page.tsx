'use client'

import { useRouter } from 'next/navigation'
import { useEffect } from 'react'
import { useAuth } from '@/lib/contexts/auth-context'

/** Planos de conteúdo estão integrados ao Meu Lançamento (Dias 12-21). Redireciona para a trilha única. */
export default function ContentPlansPage() {
  const { user, isLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace('/login')
      return
    }
    if (!isLoading) {
      router.replace('/dashboard/my-launch')
    }
  }, [user, isLoading, router])

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface">
      <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
    </div>
  )
}
