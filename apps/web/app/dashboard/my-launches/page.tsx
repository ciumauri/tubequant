'use client'

import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { listLaunches, createLaunch, type LaunchListItem } from '@/lib/api/starter'
import { translateNicheName, t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'
import { Rocket, Plus, Loader2, ArrowRight } from 'lucide-react'
import { toast } from '@/lib/utils/toast'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'

export default function MyLaunchesPage() {
  const { user, isLoading } = useAuth()
  useLocale()
  const router = useRouter()
  const [loading, setLoading] = useState(true)
  const [launches, setLaunches] = useState<LaunchListItem[]>([])
  const [activeLaunchId, setActiveLaunchId] = useState<string | null>(null)
  const [isCreating, setIsCreating] = useState(false)
  const [createModalOpen, setCreateModalOpen] = useState(false)
  const [newLaunchName, setNewLaunchName] = useState('')

  useEffect(() => {
    if (!isLoading && !user) router.replace('/login')
  }, [user, isLoading, router])

  const refreshLaunches = () => {
    if (!user) return
    listLaunches()
      .then((data) => {
        setLaunches(data.launches)
        setActiveLaunchId(data.active_launch_id)
      })
      .catch(() => {
        setLaunches([])
        setActiveLaunchId(null)
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    refreshLaunches()
  }, [user])

  const handleCreateNew = () => {
    setNewLaunchName('')
    setCreateModalOpen(true)
  }

  const handleConfirmCreate = async () => {
    setIsCreating(true)
    try {
      const launch = await createLaunch(newLaunchName.trim() || undefined)
      toast.success(t('myLaunchExt.launchCreated', 'Lançamento criado!'), {
        description: t('myLaunchExt.redirectingToWizard', 'Redirecionando para configurar...'),
      })
      setCreateModalOpen(false)
      router.push('/dashboard/starter-wizard')
    } catch (e) {
      toast.error(t('myLaunchExt.createError', 'Erro ao criar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setIsCreating(false)
    }
  }

  const formatDate = (dateStr: string) => {
    try {
      const d = new Date(dateStr)
      return d.toLocaleDateString('pt-BR', { day: '2-digit', month: 'short', year: 'numeric' })
    } catch {
      return ''
    }
  }

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    )
  }

  if (!user) return null

  return (
    <DashboardShell>
      <div data-slot="my-launches-page" className="space-y-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-lg font-semibold text-foreground">
            {t('myLaunchExt.myLaunchesTitle', 'Meus lançamentos')}
          </h2>
          <Button
            type="button"
            onClick={handleCreateNew}
            disabled={loading}
            className="gap-2"
          >
            <Plus className="size-4" />
            {t('myLaunchExt.createNewLaunch', 'Criar novo lançamento')}
          </Button>
        </div>

        {loading ? (
          <div className="flex justify-center py-12">
            <Loader2 className="size-8 animate-spin text-brand" />
          </div>
        ) : launches.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {launches.map((launch) => (
              <Link
                key={launch.id}
                href={`/dashboard/my-launch?launch_id=${launch.id}`}
                className="group flex flex-col rounded-xl border border-border bg-surface-raised p-6 transition-all hover:border-brand/30 hover:shadow-md"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow text-brand">
                    <Rocket className="size-5" />
                  </div>
                  {launch.is_active && (
                    <span className="rounded-full bg-brand/20 px-2 py-0.5 text-xs font-medium text-brand">
                      {t('myLaunchExt.active', 'Ativo')}
                    </span>
                  )}
                  <ArrowRight className="size-4 text-muted-foreground transition-transform group-hover:translate-x-1 group-hover:text-brand" />
                </div>
                <h3 className="mt-4 font-semibold text-foreground">
                  {launch.name || t('myLaunchExt.currentLaunch', 'Meu lançamento')}
                </h3>
                {launch.niche_name && (
                  <p className="mt-1 text-sm text-foreground-subtle">
                    {translateNicheName(launch.niche_name)}
                  </p>
                )}
                <p className="mt-2 text-sm text-muted-foreground">
                  {formatDate(launch.created_at)} · {t('myLaunchExt.currentLaunchDesc', 'Plano de 21 dias com 10 dias de gravação')}
                </p>
              </Link>
            ))}
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-surface/50 py-16 text-center">
            <Rocket className="size-12 text-muted-foreground" />
            <h3 className="mt-4 text-lg font-semibold text-foreground">
              {t('myLaunchExt.noLaunchesYet', 'Nenhum lançamento ainda')}
            </h3>
            <p className="mt-2 max-w-sm text-sm text-foreground-subtle">
              {t('myLaunchExt.noLaunchesDesc', 'Crie seu primeiro lançamento para começar o plano de 21 dias e lançar seu canal no YouTube.')}
            </p>
            <Button
              type="button"
              onClick={handleCreateNew}
              disabled={loading}
              className="mt-6 gap-2"
            >
              <Plus className="size-4" />
              {t('myLaunchExt.createNewLaunch', 'Criar novo lançamento')}
            </Button>
          </div>
        )}
      </div>

      <Dialog
        open={createModalOpen}
        onOpenChange={setCreateModalOpen}
        title={t('myLaunchExt.createNewLaunch', 'Criar novo lançamento')}
        description={t('myLaunchExt.createNewLaunchDesc', 'Dê um nome ao seu lançamento para identificá-lo depois.')}
        loading={isCreating}
        preventCloseOnLoading
      >
        <div className="space-y-4">
          <div>
            <label htmlFor="launch-name" className="block text-sm font-medium text-foreground mb-1">
              {t('myLaunchExt.launchName', 'Nome do lançamento')}
            </label>
            <Input
              id="launch-name"
              type="text"
              placeholder={t('myLaunchExt.launchNamePlaceholder', 'Ex: Canal de Tecnologia')}
              value={newLaunchName}
              onChange={(e) => setNewLaunchName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleConfirmCreate()}
              disabled={isCreating}
              maxLength={200}
              className="w-full"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCreateModalOpen(false)}
              disabled={isCreating}
            >
              {t('common.cancel', 'Cancelar')}
            </Button>
            <Button
              type="button"
              onClick={handleConfirmCreate}
              disabled={isCreating}
              className="gap-2"
            >
              {isCreating ? <Loader2 className="size-4 animate-spin" /> : null}
              {t('myLaunchExt.createAndContinue', 'Criar e continuar')}
            </Button>
          </div>
        </div>
      </Dialog>
    </DashboardShell>
  )
}
