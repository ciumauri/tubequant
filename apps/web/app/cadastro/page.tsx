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
import { register } from '@/lib/api/auth'
import { Loader2, Eye, EyeOff } from 'lucide-react'

export default function CadastroPage() {
  useLocale()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirmPassword, setShowConfirmPassword] = useState(false)
  const { isAuthenticated, isLoading: authLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!authLoading && isAuthenticated) router.push('/')
  }, [isAuthenticated, authLoading, router])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)

    if (password !== confirmPassword) {
      const msg = t('auth.passwordsDontMatch', 'As senhas não coincidem')
      setError(msg)
      toast.error(t('auth.validationError', 'Erro de validação'), { description: msg })
      return
    }

    if (password.length < 6) {
      const msg = t('auth.passwordMinLength', 'A senha deve ter pelo menos 6 caracteres')
      setError(msg)
      toast.error(t('auth.validationError', 'Erro de validação'), { description: msg })
      return
    }

    setIsLoading(true)
    try {
      await register({ email, password })
      toast.success(t('auth.accountCreated', 'Conta criada!'), { description: t('auth.accountCreatedDescription', 'Faça login para continuar.') })
      router.push('/login?registered=true')
    } catch (err) {
      const msg = err instanceof Error ? err.message : t('auth.registerError', 'Erro ao cadastrar.')
      setError(msg)
      toast.error(t('auth.registerError', 'Erro ao cadastrar'), { description: msg })
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-surface">
      <Header />
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <Card
          data-slot="cadastro-card"
          className="w-full max-w-md rounded-xl border border-border bg-surface-raised p-6 shadow-sm"
        >
          <CardHeader className="p-0">
            <CardTitle className="text-foreground">{t('auth.registerTitle', 'Cadastre-se')}</CardTitle>
            <CardDescription className="text-foreground-subtle">
              {t('auth.registerDescription', 'Crie sua conta no TubeQuant')}
            </CardDescription>
          </CardHeader>
          <form onSubmit={handleSubmit}>
            <CardContent className="space-y-4 p-0 pt-6">
              {error && (
                <p className="text-sm text-destructive" role="alert">
                  {error}
                </p>
              )}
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
                  disabled={isLoading}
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
                    autoComplete="new-password"
                    placeholder={t('auth.passwordPlaceholder', 'mínimo 6 caracteres')}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    minLength={6}
                    disabled={isLoading}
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
              <div className="space-y-2">
                <Label htmlFor="confirmPassword" className="text-foreground-subtle">
                  {t('auth.confirmPassword', 'Confirmar senha')}
                </Label>
                <div className="relative">
                  <Input
                    id="confirmPassword"
                    type={showConfirmPassword ? "text" : "password"}
                    autoComplete="new-password"
                    placeholder={t('auth.confirmPasswordPlaceholder', 'repita a senha')}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    required
                    minLength={6}
                    disabled={isLoading}
                    className="pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                    className="absolute right-3 top-1/2 transform -translate-y-1/2 text-muted-foreground hover:text-foreground focus:outline-none"
                    tabIndex={-1}
                  >
                    {showConfirmPassword ? (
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
                {isLoading ? <Loader2 className="size-4 animate-spin" /> : t('auth.registerSubmit', 'Cadastrar')}
              </Button>
              <p className="text-sm text-foreground-subtle">
                {t('auth.hasAccount', 'Já tem uma conta?')}{' '}
                <Link
                  href="/login"
                  className="font-medium text-brand underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface rounded"
                >
                  {t('auth.signIn', 'Entrar')}
                </Link>
              </p>
            </CardFooter>
          </form>
        </Card>
      </main>
    </div>
  )
}
