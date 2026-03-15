'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { Link } from '@/components/link'
import { toast } from '@/lib/utils/toast'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { Header } from '@/components/header'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { useAuth } from '@/lib/contexts/auth-context'
import { getGoogleAuthorizationUrl } from '@/lib/api/auth'
import { Loader2, Mail, Eye, EyeOff } from 'lucide-react'

export default function LoginPage() {
  useLocale()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const { login, isAuthenticated, isLoading: authLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!authLoading && isAuthenticated) router.push('/dashboard/my-launches')
  }, [isAuthenticated, authLoading, router])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setIsLoading(true)
    try {
      await login({ email, password })
    } catch (err) {
      const msg = err instanceof Error ? err.message : t('auth.loginError', 'Erro ao fazer login.')
      setError(msg)
      toast.error(t('auth.loginError', 'Erro ao fazer login'), { description: msg })
    } finally {
      setIsLoading(false)
    }
  }

  const handleGoogleLogin = async () => {
    try {
      setError(null)
      setIsLoading(true)
      const url = await getGoogleAuthorizationUrl()
      window.location.href = url
    } catch (err) {
      const msg = err instanceof Error ? err.message : t('auth.loginErrorGoogle', 'Erro ao iniciar login com Google')
      setError(msg)
      toast.error(t('auth.loginErrorGoogle', 'Erro ao fazer login com Google'), { description: msg })
      setIsLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-surface">
      <Header />
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <Card
          data-slot="login-card"
          className="w-full max-w-md rounded-xl border border-border bg-surface-raised p-6 shadow-sm"
        >
          <CardHeader className="p-0">
            <CardTitle className="text-foreground">{t('auth.loginTitle', 'Entrar')}</CardTitle>
            <CardDescription className="text-foreground-subtle">
              {t('auth.loginDescription', 'Entre com sua conta para continuar')}
            </CardDescription>
          </CardHeader>
          <div className="space-y-4">
            <CardContent className="space-y-4 p-0 pt-6">
              {error && (
                <p className="text-sm text-destructive" role="alert">
                  {error}
                </p>
              )}
              <Button
                type="button"
                variant="outline"
                className="w-full"
                onClick={handleGoogleLogin}
                disabled={isLoading}
              >
                <Mail className="mr-2 size-4" />
                {t('auth.loginWithGoogle', 'Entrar com Google')}
              </Button>
              <div className="relative">
                <div className="absolute inset-0 flex items-center">
                  <span className="w-full border-t border-border" />
                </div>
                <div className="relative flex justify-center text-xs uppercase">
                  <span className="bg-surface-raised px-2 text-foreground-subtle">{t('auth.or', 'ou')}</span>
                </div>
              </div>
            </CardContent>
            <form onSubmit={handleSubmit}>
            <CardContent className="space-y-4 pt-0">
              <div className="space-y-2">
                <Label htmlFor="email" className="text-foreground-subtle">
                  {t('auth.email', 'Email')}
                </Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  placeholder={t('auth.emailPlaceholder', 'seu@email.com')}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="password" className="text-foreground-subtle">
                  {t('auth.password', 'Senha')}
                </Label>
                <div className="relative">
                  <Input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    className="pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 transform -translate-y-1/2 text-muted-foreground hover:text-foreground focus:outline-none"
                    tabIndex={-1}
                  >
                    {showPassword ? (
                      <EyeOff className="size-4" />
                    ) : (
                      <Eye className="size-4" />
                    )}
                  </button>
                </div>
              </div>
            </CardContent>
            <CardFooter className="flex flex-col gap-4 p-0 pt-6">
              <Button type="submit" className="w-full" disabled={isLoading} variant="primary">
                {isLoading ? <Loader2 className="size-4 animate-spin" /> : t('auth.loginSubmit', 'Entrar')}
              </Button>
              <p className="text-sm text-foreground-subtle">
                {t('auth.noAccount', 'Não tem uma conta?')}{' '}
                <Link
                  href="/cadastro"
                  className="font-medium text-brand underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface rounded"
                >
                  {t('auth.signUp', 'Cadastre-se')}
                </Link>
              </p>
            </CardFooter>
          </form>
          </div>
        </Card>
      </main>
    </div>
  )
}
