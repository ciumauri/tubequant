'use client'

import { useEffect, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import { toast } from '@/lib/utils/toast'
import { Loader2 } from 'lucide-react'
import { getApiBaseUrl } from '@/lib/api/config'

export default function GoogleCallbackPage() {
  const router = useRouter()
  const [error, setError] = useState<string | null>(null)
  const processedRef = useRef(false)

  useEffect(() => {
    const handleCallback = async () => {
      const params = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null
      const code = params?.get('code') ?? null
      const state = params?.get('state') ?? ''

      if (!code) {
        const msg = 'Nenhum código de autorização recebido do Google'
        setError(msg)
        toast.error('Erro ao fazer login com Google', { description: msg })
        setTimeout(() => router.push('/login'), 3000)
        return
      }

      if (processedRef.current) return
      processedRef.current = true

      try {
        const apiUrl = getApiBaseUrl()
        const response = await fetch(
          `${apiUrl}/api/auth/google/callback?code=${encodeURIComponent(code)}&state=${encodeURIComponent(state)}`,
          { method: 'POST' }
        )

        if (!response.ok) {
          const errorData = await response.json().catch(() => ({}))
          throw new Error(typeof errorData.detail === 'string' ? errorData.detail : 'Erro ao fazer login com Google')
        }

        const data = await response.json()

        if (!data.success || !data.access_token) {
          throw new Error('Nenhum token recebido do servidor')
        }

        if (typeof window !== 'undefined') {
          localStorage.setItem('access_token', data.access_token)
          localStorage.setItem('user', JSON.stringify(data.user))
        }

        toast.success('Login com Google realizado com sucesso!', {
          description: `Bem-vindo, ${data.user?.email ?? ''}!`,
        })

        window.location.href = '/dashboard/my-launches'
      } catch (err) {
        const errorMessage = err instanceof Error ? err.message : 'Erro ao fazer login com Google'
        setError(errorMessage)
        toast.error('Erro ao fazer login com Google', { description: errorMessage })
        setTimeout(() => router.push('/login'), 3000)
      }
    }

    handleCallback()
  }, [router])

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-surface">
      {error ? (
        <div className="text-center">
          <h1 className="text-2xl font-bold text-destructive">Erro ao fazer login</h1>
          <p className="mt-2 text-foreground-subtle">{error}</p>
          <p className="mt-4 text-sm text-foreground-subtle">Redirecionando para login...</p>
        </div>
      ) : (
        <>
          <Loader2 className="size-8 animate-spin text-brand" />
          <p className="text-lg text-foreground-subtle">Fazendo login com Google...</p>
        </>
      )}
    </div>
  )
}
