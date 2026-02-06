'use client'

import Link from 'next/link'
import { useAuth } from '@/lib/contexts/auth-context'
import { buttonVariants } from '@/components/ui/button'
import { BarChart3 } from 'lucide-react'

export default function HomePage() {
  const { user, isLoading } = useAuth()

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-8 bg-surface px-4">
      <div className="flex items-center gap-2">
        <BarChart3 className="size-10 text-brand" />
        <span className="text-2xl font-semibold tracking-tight">TubeQuant</span>
      </div>
      <p className="text-center text-foreground-subtle">
        Monitoramento estratégico de YouTube — VPH e outliers.
      </p>
      <div className="flex flex-col gap-3 sm:flex-row">
        {!isLoading && !user && (
          <>
            <Link href="/login" className={buttonVariants({ variant: 'default' })}>
              Entrar
            </Link>
            <Link href="/cadastro" className={buttonVariants({ variant: 'outline' })}>
              Cadastre-se
            </Link>
          </>
        )}
        {!isLoading && user && (
          <Link href="/dashboard" className={buttonVariants({ variant: 'default' })}>
            Dashboard
          </Link>
        )}
      </div>
    </div>
  )
}
