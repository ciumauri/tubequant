'use client'

import { useRouter } from 'next/navigation'
import { Link } from '@/components/link'
import { useEffect, useState } from 'react'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import {
  listLaunches,
  createLaunch,
  archiveLaunch,
  deleteLaunch,
  unarchiveLaunch,
  updateLaunch,
  LaunchLimitError,
  type LaunchListItem,
  type LaunchLimitExceededError,
} from '@/lib/api/starter'
import { translateNicheName, t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'
import { Rocket, Plus, Loader2, ArrowRight, Pencil, Archive, Trash2, RotateCcw, Lock } from 'lucide-react'
import { toast } from '@/lib/utils/toast'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { UpgradeModal } from '@/components/dashboard/upgrade-modal'
import { Hint } from '@/components/ui/hint'
import { createLaunchFromChannelUrlLikeDiscovery } from '@/lib/utils/bootstrap-launch-from-channel-model'

export default function MyLaunchesPage() {
  const { user, isLoading } = useAuth()
  useLocale()
  const router = useRouter()
  const [loading, setLoading] = useState(true)
  const [launches, setLaunches] = useState<LaunchListItem[]>([])
  const [activeLaunchId, setActiveLaunchId] = useState<string | null>(null)
  const [planLimit, setPlanLimit] = useState(1)
  const [activeCount, setActiveCount] = useState(0)
  const [isCreating, setIsCreating] = useState(false)
  const [createModalOpen, setCreateModalOpen] = useState(false)
  const [newLaunchName, setNewLaunchName] = useState('')
  const [newLaunchChannel, setNewLaunchChannel] = useState('')
  const [newLaunchTargetMarket, setNewLaunchTargetMarket] = useState<'BR' | 'GLOBAL'>('BR')
  const [editModalOpen, setEditModalOpen] = useState(false)
  const [editingLaunch, setEditingLaunch] = useState<LaunchListItem | null>(null)
  const [editName, setEditName] = useState('')
  const [isUpdating, setIsUpdating] = useState(false)
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false)
  const [upgradeLimitInfo, setUpgradeLimitInfo] = useState<LaunchLimitExceededError | null>(null)
  const [archivingId, setArchivingId] = useState<string | null>(null)
  const [archiveConfirmOpen, setArchiveConfirmOpen] = useState(false)
  const [archiveTarget, setArchiveTarget] = useState<LaunchListItem | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<LaunchListItem | null>(null)
  const [unarchivingId, setUnarchivingId] = useState<string | null>(null)
  const canUnarchive = ['pro', 'enterprise'].includes((user?.subscription_plan || '').toLowerCase())

  useEffect(() => {
    if (!isLoading && !user) router.replace('/login')
  }, [user, isLoading, router])

  const refreshLaunches = () => {
    if (!user) return
    listLaunches()
      .then((data) => {
        setLaunches(data.launches)
        setActiveLaunchId(data.active_launch_id)
        setPlanLimit(data.plan_limit ?? 1)
        setActiveCount(data.active_count ?? 0)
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
    setNewLaunchChannel('')
    setCreateModalOpen(true)
  }

  const handleConfirmCreate = async () => {
    setIsCreating(true)
    try {
      const channel = newLaunchChannel.trim()
      let launchId: string
      if (channel) {
        const r = await createLaunchFromChannelUrlLikeDiscovery(channel, {
          name: newLaunchName.trim() || undefined,
          target_market: newLaunchTargetMarket,
        })
        launchId = r.launchId
      } else {
        const launch = await createLaunch({
          name: newLaunchName.trim() || undefined,
          target_market: newLaunchTargetMarket,
        })
        launchId = launch.id
      }
      toast.success(t('myLaunchExt.launchCreated', 'Lançamento criado!'))
      setCreateModalOpen(false)
      router.push(`/dashboard/my-launch?launch_id=${launchId}`)
    } catch (e) {
      if (e instanceof LaunchLimitError) {
        setCreateModalOpen(false)
        setUpgradeLimitInfo(e.info)
        setUpgradeModalOpen(true)
        return
      }
      toast.error(t('myLaunchExt.createError', 'Erro ao criar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setIsCreating(false)
    }
  }

  const handleArchiveClick = (launch: LaunchListItem, e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setArchiveTarget(launch)
    setArchiveConfirmOpen(true)
  }

  const handleDeleteClick = (launch: LaunchListItem, e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setDeleteTarget(launch)
    setDeleteConfirmOpen(true)
  }

  const handleConfirmArchive = async () => {
    if (!archiveTarget) return
    setArchivingId(archiveTarget.id)
    setArchiveConfirmOpen(false)
    try {
      await archiveLaunch(archiveTarget.id)
      toast.success(t('myLaunchExt.launchArchived', 'Lançamento arquivado'), {
        description: t('myLaunchExt.launchArchivedDesc', 'O slot foi liberado.'),
      })
      refreshLaunches()
    } catch (e) {
      toast.error(t('myLaunchExt.archiveError', 'Erro ao arquivar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setArchivingId(null)
      setArchiveTarget(null)
    }
  }

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return
    setDeletingId(deleteTarget.id)
    setDeleteConfirmOpen(false)
    try {
      await deleteLaunch(deleteTarget.id)
      toast.success(t('myLaunchExt.launchDeleted', 'Lançamento deletado'), {
        description: t('myLaunchExt.launchDeletedDesc', 'A remoção é permanente.'),
      })
      refreshLaunches()
    } catch (e) {
      toast.error(t('myLaunchExt.deleteError', 'Erro ao deletar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setDeletingId(null)
      setDeleteTarget(null)
    }
  }

  const handleUnarchive = async (launch: LaunchListItem, e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setUnarchivingId(launch.id)
    try {
      await unarchiveLaunch(launch.id)
      toast.success(t('myLaunchExt.launchUnarchived', 'Lançamento restaurado'), {
        description: t('myLaunchExt.launchUnarchivedDesc', 'O lançamento voltou a ocupar um slot do plano.'),
      })
      refreshLaunches()
    } catch (err) {
      const msg = err instanceof Error ? err.message : undefined
      toast.error(t('myLaunchExt.unarchiveError', 'Erro ao restaurar'), { description: msg })
    } finally {
      setUnarchivingId(null)
    }
  }

  const handleEditLaunch = (launch: LaunchListItem, e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setEditingLaunch(launch)
    setEditName(launch.name || '')
    setEditModalOpen(true)
  }

  const handleConfirmEdit = async () => {
    if (!editingLaunch) return
    setIsUpdating(true)
    try {
      const updated = await updateLaunch(editingLaunch.id, { name: editName.trim() || undefined })
      setLaunches((prev) =>
        prev.map((l) => (l.id === updated.id ? { ...l, ...updated } : l))
      )
      toast.success(t('myLaunchExt.launchUpdated', 'Lançamento atualizado!'))
      setEditModalOpen(false)
      setEditingLaunch(null)
    } catch (e) {
      toast.error(t('myLaunchExt.updateError', 'Erro ao atualizar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setIsUpdating(false)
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
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold text-foreground">
              {t('myLaunchExt.myLaunchesTitle', 'Meus lançamentos')}
            </h2>
            {!loading && (
              <p className="text-sm text-muted-foreground">
                {`${activeCount} de ${planLimit} slot${planLimit !== 1 ? 's' : ''} ocupado${activeCount !== 1 ? 's' : ''}`}
              </p>
            )}
          </div>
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
          <div id="launches-list" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {launches.map((launch) => {
              const cardContent = (
                <>
                  <div className="flex items-start justify-between gap-2">
                    <div className={cn(
                      'flex h-10 w-10 shrink-0 items-center justify-center rounded-lg',
                      launch.is_archived ? 'bg-muted text-muted-foreground' : 'bg-primary-glow text-brand'
                    )}>
                      <Rocket className="size-5" />
                    </div>
                    <div className="flex items-center gap-2 flex-wrap">
                      {launch.is_archived ? (
                        <span className="rounded-full px-2 py-0.5 text-xs font-medium bg-muted text-muted-foreground">
                          {t('myLaunchExt.statusArchived', 'Arquivado')}
                        </span>
                      ) : (
                        <span
                          className={cn(
                            'rounded-full px-2 py-0.5 text-xs font-medium',
                            launch.status === 'completed' && 'bg-green-500/20 text-green-600 dark:text-green-400',
                            launch.status === 'in_progress' && 'bg-amber-500/20 text-amber-600 dark:text-amber-400',
                            launch.status === 'not_started' && 'bg-muted text-muted-foreground'
                          )}
                        >
                          {launch.status === 'completed'
                            ? t('myLaunchExt.statusCompleted', 'Finalizado')
                            : launch.status === 'in_progress'
                              ? t('myLaunchExt.statusInProgress', 'Em andamento')
                              : t('myLaunchExt.statusNotStarted', 'Não iniciado')}
                        </span>
                      )}
                      {!launch.is_archived && (
                        <Hint text={t('myLaunchExt.editLaunch', 'Editar lançamento')}>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            className="size-8 shrink-0 opacity-70 hover:opacity-100"
                            onClick={(e) => handleEditLaunch(launch, e)}
                            aria-label={t('myLaunchExt.editLaunch', 'Editar lançamento')}
                          >
                            <Pencil className="size-4" />
                          </Button>
                        </Hint>
                      )}
                      {!launch.is_archived && (
                        <Hint text={t('myLaunchExt.archiveLaunch', 'Arquivar lançamento')}>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            className="size-8 shrink-0 opacity-50 hover:opacity-100 hover:text-destructive"
                            onClick={(e) => handleArchiveClick(launch, e)}
                            disabled={archivingId === launch.id}
                            aria-label={t('myLaunchExt.archiveLaunch', 'Arquivar lançamento')}
                          >
                            {archivingId === launch.id
                              ? <Loader2 className="size-4 animate-spin" />
                              : <Archive className="size-4" />
                            }
                          </Button>
                        </Hint>
                      )}
                      {launch.is_archived && (
                        <Hint
                          text={
                            canUnarchive
                              ? t('myLaunchExt.unarchiveLaunch', 'Restaurar lançamento')
                              : t('myLaunchExt.unarchiveProOnly', 'Restaurar (Pro/Enterprise)')
                          }
                        >
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            className="size-8 shrink-0 opacity-50 hover:opacity-100 hover:text-foreground"
                            onClick={(e) => {
                              if (!canUnarchive) {
                                e.preventDefault()
                                e.stopPropagation()
                                setUpgradeModalOpen(true)
                                return
                              }
                              void handleUnarchive(launch, e)
                            }}
                            disabled={unarchivingId === launch.id}
                            aria-label={t('myLaunchExt.unarchiveLaunch', 'Restaurar lançamento')}
                          >
                            {unarchivingId === launch.id ? (
                              <Loader2 className="size-4 animate-spin" />
                            ) : canUnarchive ? (
                              <RotateCcw className="size-4" />
                            ) : (
                              <Lock className="size-4" />
                            )}
                          </Button>
                        </Hint>
                      )}
                      {launch.is_archived && (
                        <Hint text={t('myLaunchExt.deleteLaunch', 'Deletar lançamento')}>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            className="size-8 shrink-0 opacity-50 hover:opacity-100 hover:text-destructive"
                            onClick={(e) => handleDeleteClick(launch, e)}
                            disabled={deletingId === launch.id}
                            aria-label={t('myLaunchExt.deleteLaunch', 'Deletar lançamento')}
                          >
                            {deletingId === launch.id
                              ? <Loader2 className="size-4 animate-spin" />
                              : <Trash2 className="size-4" />
                            }
                          </Button>
                        </Hint>
                      )}
                      {!launch.is_archived && (
                        <ArrowRight className="size-4 text-muted-foreground transition-transform group-hover:translate-x-1 group-hover:text-brand" />
                      )}
                    </div>
                  </div>
                  <h3 className={cn('mt-4 font-semibold', launch.is_archived ? 'text-muted-foreground' : 'text-foreground')}>
                    {launch.name || t('myLaunchExt.currentLaunch', 'Meu lançamento')}
                  </h3>
                  {launch.niche_name && (
                    <p className="mt-1 text-sm text-foreground-subtle">
                      {translateNicheName(launch.niche_name)}
                    </p>
                  )}
                  <p className="mt-2 text-sm text-muted-foreground">
                    {formatDate(launch.created_at)}
                    {launch.status !== 'not_started' && !launch.is_archived && (
                      <span className="ml-1">· {launch.progress_percentage}%</span>
                    )}
                  </p>
                </>
              )

              if (launch.is_archived) {
                return (
                  <div
                    key={launch.id}
                    className="flex flex-col rounded-xl border border-border bg-surface-raised/50 p-6 opacity-60"
                  >
                    {cardContent}
                  </div>
                )
              }

              return (
                <Link
                  key={launch.id}
                  href={`/dashboard/my-launch?launch_id=${launch.id}`}
                  className={cn(
                    'group flex flex-col rounded-xl border bg-surface-raised p-6 transition-all hover:border-brand/30 hover:shadow-md',
                    launch.is_active ? 'border-l-4 border-l-brand' : 'border-border'
                  )}
                >
                  {cardContent}
                </Link>
              )
            })}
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
        description={t(
          'myLaunchExt.createNewLaunchDesc',
          'Crie um lançamento vazio ou informe um canal para importar nicho e otimizador automaticamente.'
        )}
        loading={isCreating}
        preventCloseOnLoading
      >
        <div className="space-y-4">
          <div>
            <label htmlFor="launch-channel" className="block text-sm font-medium text-foreground mb-1">
              {t('myLaunchExt.launchChannelOptional', 'Canal do YouTube (opcional)')}
            </label>
            <Input
              id="launch-channel"
              type="text"
              placeholder={t('myLaunchExt.launchChannelPlaceholder', 'Ex: https://www.youtube.com/@CazeTV')}
              value={newLaunchChannel}
              onChange={(e) => setNewLaunchChannel(e.target.value)}
              disabled={isCreating}
              className="w-full"
            />
          </div>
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
          <div>
            <label className="block text-sm font-medium text-foreground mb-1" title={t('myLaunchExt.tooltipKeyword', 'Ative para pesquisar tendências diretamente no mercado americano e encontrar nichos de alto CPM.')}>
              {t('myLaunchExt.targetMarket', 'Mercado alvo')}
            </label>
            <Select
              value={newLaunchTargetMarket}
              onValueChange={(v) => setNewLaunchTargetMarket(v as 'BR' | 'GLOBAL')}
              disabled={isCreating}
            >
              <SelectTrigger className="h-9 w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent position="popper" className="z-100">
                <SelectItem value="BR">{t('myLaunchExt.marketNational', 'BR — volume Brasil, roteiros em PT-BR')}</SelectItem>
                <SelectItem value="GLOBAL">{t('myLaunchExt.marketGlobal', 'Global — CPM alto (USA/UK), roteiros em EN-US')}</SelectItem>
              </SelectContent>
            </Select>
            <p className="mt-1 text-xs text-muted-foreground" title={t('myLaunchExt.tooltipScript', "Selecione 'Inglês (US)' para que a IA gere um roteiro com gírias e ganchos nativos dos EUA.")}>
              {newLaunchTargetMarket === 'GLOBAL'
                ? t('myLaunchExt.scriptLanguageEn', 'Idioma dos roteiros: Inglês (EN-US)')
                : t('myLaunchExt.scriptLanguagePt', 'Idioma dos roteiros: Português (PT-BR)')}
            </p>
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

      <Dialog
        open={editModalOpen}
        onOpenChange={(open) => {
          setEditModalOpen(open)
          if (!open) setEditingLaunch(null)
        }}
        title={t('myLaunchExt.editLaunch', 'Editar lançamento')}
        description={t('myLaunchExt.editLaunchDesc', 'Altere o nome ou outros dados do lançamento.')}
        loading={isUpdating}
        preventCloseOnLoading
      >
        <div className="space-y-4">
          <div>
            <label htmlFor="edit-launch-name" className="block text-sm font-medium text-foreground mb-1">
              {t('myLaunchExt.launchName', 'Nome do lançamento')}
            </label>
            <Input
              id="edit-launch-name"
              type="text"
              placeholder={t('myLaunchExt.launchNamePlaceholder', 'Ex: Canal de Tecnologia')}
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleConfirmEdit()}
              disabled={isUpdating}
              maxLength={200}
              className="w-full"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setEditModalOpen(false)}
              disabled={isUpdating}
            >
              {t('common.cancel', 'Cancelar')}
            </Button>
            <Button
              type="button"
              onClick={handleConfirmEdit}
              disabled={isUpdating || !editName.trim()}
              className="gap-2"
            >
              {isUpdating ? <Loader2 className="size-4 animate-spin" /> : null}
              {t('common.save', 'Salvar')}
            </Button>
          </div>
        </div>
      </Dialog>
      <Dialog
        open={archiveConfirmOpen}
        onOpenChange={(open) => {
          setArchiveConfirmOpen(open)
          if (!open) setArchiveTarget(null)
        }}
        title={t('myLaunchExt.archiveConfirmTitle', 'Arquivar lançamento?')}
        description={t(
          'myLaunchExt.archiveConfirmDesc',
          `O lançamento "${archiveTarget?.name}" será arquivado e o slot ficará disponível para um novo lançamento.`
        )}
        loading={!!archivingId}
      >
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => { setArchiveConfirmOpen(false); setArchiveTarget(null) }}
          >
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            type="button"
            variant="outline"
            className="gap-2 border-destructive text-destructive hover:bg-destructive/10"
            onClick={handleConfirmArchive}
          >
            {t('myLaunchExt.archiveConfirmBtn', 'Sim, arquivar')}
          </Button>
        </div>
      </Dialog>

      <Dialog
        open={deleteConfirmOpen}
        onOpenChange={(open) => {
          setDeleteConfirmOpen(open)
          if (!open) setDeleteTarget(null)
        }}
        title={t('myLaunchExt.deleteConfirmTitle', 'Deletar lançamento?')}
        description={t(
          'myLaunchExt.deleteConfirmDesc',
          `O lançamento \"${deleteTarget?.name}\" será deletado permanentemente. Esta ação não pode ser desfeita.`
        )}
        loading={!!deletingId}
      >
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => { setDeleteConfirmOpen(false); setDeleteTarget(null) }}
          >
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            type="button"
            variant="outline"
            className="gap-2 border-destructive bg-destructive/5 text-destructive hover:bg-destructive/10"
            onClick={handleConfirmDelete}
          >
            {t('myLaunchExt.deleteConfirmBtn', 'Sim, deletar')}
          </Button>
        </div>
      </Dialog>

      <UpgradeModal
        open={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        limitInfo={upgradeLimitInfo}
        onArchive={() => {
          const el = document.getElementById('launches-list')
          if (el) el.scrollIntoView({ behavior: 'smooth' })
        }}
      />
    </DashboardShell>
  )
}
