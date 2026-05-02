'use client'

import { useState, useEffect, useCallback } from 'react'
import { Search, Loader2, Trash2, ChevronLeft, ChevronRight, ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
} from '@/components/ui/dialog'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { toast } from '@/lib/utils/toast'
import { cn } from '@/lib/utils'
import {
  adminListUsers,
  adminDeleteUser,
  adminUpdateUserPlan,
  type AdminUser,
  type AdminUserRole,
  type SubscriptionPlan,
  PLAN_LABELS,
} from '@/lib/api/admin-users'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const PLANS: SubscriptionPlan[] = ['starter', 'creator', 'pro', 'enterprise']

const PLAN_COLORS: Record<SubscriptionPlan, string> = {
  starter: 'bg-muted text-muted-foreground',
  creator: 'bg-blue-500/15 text-blue-600 dark:text-blue-400',
  pro: 'bg-purple-500/15 text-purple-600 dark:text-purple-400',
  enterprise: 'bg-amber-500/15 text-amber-600 dark:text-amber-400',
}

const getRoleLabels = (tFn: (key: string, fallback: string) => string): Record<AdminUserRole, string> => ({
  USER: tFn('adminExt.user', 'Usuário'),
  ADMIN: tFn('adminExt.administrator', 'Administrador'),
})

function formatDate(dateStr: string) {
  try {
    const d = new Date(dateStr)
    return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' })
  } catch {
    return '—'
  }
}

export function AdminUsersPage() {
  useLocale()
  const [users, setUsers] = useState<AdminUser[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [skip, setSkip] = useState(0)
  const [limit] = useState(20)
  const [roleFilter, setRoleFilter] = useState<string>('all')
  const [searchEmail, setSearchEmail] = useState('')
  const [searchEmailDebounced, setSearchEmailDebounced] = useState('')
  const [actionLoading, setActionLoading] = useState<string | null>(null)
  const [deleteConfirm, setDeleteConfirm] = useState<AdminUser | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [planTarget, setPlanTarget] = useState<AdminUser | null>(null)
  const [planModalOpen, setPlanModalOpen] = useState(false)
  const [selectedPlan, setSelectedPlan] = useState<SubscriptionPlan>('starter')
  const [updatingPlan, setUpdatingPlan] = useState(false)

  const loadUsers = useCallback(async () => {
    setLoading(true)
    try {
      const res = await adminListUsers({
        skip,
        limit,
        role: roleFilter && roleFilter !== 'all' ? (roleFilter as AdminUserRole) : undefined,
        search_email: searchEmailDebounced || undefined,
      })
      setUsers(res.items)
      setTotal(res.total)
    } catch (err) {
      toast.error(t('adminExt.loadUsersError', 'Erro ao carregar usuários'), {
        description: err instanceof Error ? err.message : t('adminExt.tryAgain', 'Tente novamente.'),
      })
    } finally {
      setLoading(false)
    }
  }, [skip, limit, roleFilter, searchEmailDebounced])

  useEffect(() => {
    loadUsers()
  }, [loadUsers])

  useEffect(() => {
    const timeoutId = setTimeout(() => setSearchEmailDebounced(searchEmail), 400)
    return () => clearTimeout(timeoutId)
  }, [searchEmail])

  const handleDelete = async (user: AdminUser) => {
    setDeleting(true)
    try {
      await adminDeleteUser(user.id)
      toast.success(t('adminExt.userDeleted', 'Usuário excluído'), {
        description: t('adminExt.userDeactivatedDesc', '{{email}} foi desativado (exclusão lógica).').replace('{{email}}', user.email),
      })
      setDeleteConfirm(null)
      await loadUsers()
    } catch (err) {
      toast.error(t('adminExt.deleteUserError', 'Erro ao excluir usuário'), {
        description: err instanceof Error ? err.message : t('adminExt.tryAgain', 'Tente novamente.'),
      })
    } finally {
      setDeleting(false)
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / limit))
  const currentPage = Math.floor(skip / limit) + 1

  const openPlanModal = (u: AdminUser) => {
    setPlanTarget(u)
    setSelectedPlan((u.subscription_plan as SubscriptionPlan) || 'starter')
    setPlanModalOpen(true)
  }

  const handleConfirmPlan = async () => {
    if (!planTarget) return
    setUpdatingPlan(true)
    try {
      const updated = await adminUpdateUserPlan(planTarget.id, selectedPlan)
      setUsers((prev) => prev.map((x) => (x.id === updated.id ? { ...x, ...updated } : x)))
      toast.success(
        t('adminExt.planUpdated', 'Plano atualizado para {{plan}}.').replace(
          '{{plan}}',
          PLAN_LABELS[selectedPlan]
        )
      )
      setPlanModalOpen(false)
      setPlanTarget(null)
    } catch (err) {
      toast.error(t('adminExt.planUpdateError', 'Erro ao alterar plano'), {
        description: err instanceof Error ? err.message : t('adminExt.tryAgain', 'Tente novamente.'),
      })
    } finally {
      setUpdatingPlan(false)
    }
  }

  return (
    <div data-slot="admin-users-page" className="flex flex-col gap-6">
      <div className="flex flex-col gap-4 rounded-xl border border-border bg-surface-raised p-6">
        <div>
          <h3 className="text-sm font-semibold text-foreground">{t('adminExt.userList', 'Lista de usuários')}</h3>
          <p className="mt-0.5 text-xs text-foreground-subtle">
            {t('adminExt.filterHint', 'Filtre por papel ou email. Excluir desativa a conta (exclusão lógica).')}
          </p>
        </div>

        <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-2">
            <Label htmlFor="search-email">{t('admin.searchByEmail', 'Buscar por email')}</Label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-foreground-subtle" />
              <Input
                id="search-email"
                type="search"
                placeholder={t('adminExt.emailPlaceholder', 'ex: usuario@email.com')}
                value={searchEmail}
                onChange={(e) => setSearchEmail(e.target.value)}
                className="pl-9"
              />
            </div>
          </div>
          <div className="w-full space-y-2 sm:w-48">
            <Label>{t('adminExt.role', 'Papel')}</Label>
            <Select value={roleFilter} onValueChange={(v) => setRoleFilter(String(v ?? ''))}>
              <SelectTrigger>
                <SelectValue placeholder={t('admin.allOption', 'Todos')} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{t('admin.allOption', 'Todos')}</SelectItem>
                <SelectItem value="USER">{getRoleLabels(t).USER}</SelectItem>
                <SelectItem value="ADMIN">{getRoleLabels(t).ADMIN}</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="size-8 animate-spin text-foreground-subtle" />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full min-w-[960px] text-sm">
                <thead>
                  <tr className="border-b border-border bg-surface/50">
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.email', 'Email')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.role', 'Papel')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.plan', 'Plano')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.trialCol', 'Trial')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.paymentsCol', 'Pagamentos')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.lastPaidCol', 'Último pago')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.registration', 'Cadastro')}</th>
                    <th className="px-4 py-2 text-right font-medium text-foreground">{t('adminExt.actions', 'Ações')}</th>
                  </tr>
                </thead>
                <tbody>
                  {users.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-foreground-subtle">
                        {t('adminExt.noUsersFound', 'Nenhum usuário encontrado.')}
                      </td>
                    </tr>
                  ) : (
                    users.map((user) => {
                      const plan = user.subscription_plan as SubscriptionPlan
                      const trialLabel =
                        user.trial_active && user.trial_ends_at
                          ? `${t('adminExt.trialUntilShort', 'Até')} ${formatDate(user.trial_ends_at)}`
                          : '—'
                      const paymentsLabel = `${user.billing_fulfilled_count ?? 0} ok · ${user.billing_sessions_total ?? 0} ${t('adminExt.sessionsShort', 'sessões')}`
                      const lastPaid =
                        user.last_fulfilled_payment_at != null
                          ? new Date(user.last_fulfilled_payment_at).toLocaleString('pt-BR', {
                              day: '2-digit',
                              month: 'short',
                              year: 'numeric',
                              hour: '2-digit',
                              minute: '2-digit',
                            })
                          : '—'
                      return (
                      <tr key={user.id} className="border-b border-border last:border-0">
                        <td className="max-w-[180px] truncate px-4 py-2 font-medium" title={user.email}>
                          {user.email}
                        </td>
                        <td className="px-4 py-2">
                          <span
                            className={cn(
                              'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium',
                              user.role === 'ADMIN'
                                ? 'bg-red-500/15 text-red-600 dark:text-red-400'
                                : 'bg-muted text-muted-foreground'
                            )}
                          >
                            {user.role === 'ADMIN' && <ShieldCheck className="size-3" />}
                            {getRoleLabels(t)[user.role]}
                          </span>
                        </td>
                        <td className="px-4 py-2">
                          <button
                            type="button"
                            onClick={() => openPlanModal(user)}
                            className={cn(
                              'rounded-full px-2 py-0.5 text-xs font-medium transition-opacity hover:opacity-70',
                              PLAN_COLORS[plan] ?? 'bg-muted text-muted-foreground'
                            )}
                            title={t('adminExt.changePlanHint', 'Clique para alterar o plano')}
                          >
                            {PLAN_LABELS[plan] ?? user.subscription_plan}
                          </button>
                        </td>
                        <td className="max-w-[130px] px-4 py-2 text-xs text-foreground-subtle" title={user.trial_ends_at ?? undefined}>
                          {user.trial_active ? (
                            <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-emerald-700 dark:text-emerald-400">
                              {trialLabel}
                            </span>
                          ) : (
                            trialLabel
                          )}
                        </td>
                        <td className="whitespace-nowrap px-4 py-2 text-xs text-foreground-subtle">{paymentsLabel}</td>
                        <td className="whitespace-nowrap px-4 py-2 text-xs text-foreground-subtle">{lastPaid}</td>
                        <td className="whitespace-nowrap px-4 py-2 text-foreground-subtle">
                          {user.created_at ? formatDate(user.created_at) : '—'}
                        </td>
                        <td className="px-4 py-2 text-right">
                          {user.role !== 'ADMIN' && (
                            <Button
                              variant="outline"
                              size="sm"
                              className="h-8 text-destructive hover:text-destructive"
                              onClick={() => setDeleteConfirm(user)}
                              disabled={!!actionLoading}
                              title={t('adminExt.deleteDeactivate', 'Excluir (desativar conta)')}
                            >
                              {actionLoading === user.id ? (
                                <Loader2 className="size-4 animate-spin" />
                              ) : (
                                <Trash2 className="size-4" />
                              )}
                            </Button>
                          )}
                          {user.role === 'ADMIN' && (
                            <span className="text-xs text-foreground-subtle">—</span>
                          )}
                        </td>
                      </tr>
                      )
                    })
                  )}
                </tbody>
              </table>
            </div>

            {totalPages > 1 && (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm text-foreground-subtle">
                  {t('adminExt.usersCountPagination', '{{count}} usuário(s) · página {{current}} de {{total}}').replace('{{count}}', String(total)).replace('{{current}}', String(currentPage)).replace('{{total}}', String(totalPages))}
                </p>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setSkip(Math.max(0, skip - limit))}
                    disabled={skip === 0}
                  >
                    <ChevronLeft className="size-4" />
                    {t('adminExt.previous', 'Anterior')}
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setSkip(skip + limit)}
                    disabled={skip + limit >= total}
                  >
                    {t('adminExt.next', 'Próxima')}
                    <ChevronRight className="size-4" />
                  </Button>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      <Dialog
        open={!!deleteConfirm}
        onOpenChange={(open) => !open && setDeleteConfirm(null)}
        title={t('admin.deleteUserTitle', 'Excluir usuário')}
        description={
          deleteConfirm
            ? t('adminExt.deactivateConfirm', 'Desativar "{{email}}"? A conta não poderá mais fazer login. Esta ação não remove dados históricos.').replace('{{email}}', deleteConfirm.email)
            : ''
        }
        preventCloseOnLoading={true}
        loading={deleting}
      >
        <DialogContent>
          <p className="text-sm text-foreground-subtle">
            {t('adminExt.deactivateDisclaimer', 'O usuário será desativado (exclusão lógica). Para reativar, seria necessário suporte no banco.')}
          </p>
        </DialogContent>
        <DialogFooter>
          <Button variant="outline" onClick={() => setDeleteConfirm(null)} disabled={deleting}>
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            onClick={() => deleteConfirm && handleDelete(deleteConfirm)}
            disabled={deleting}
          >
            {deleting ? <Loader2 className="size-4 animate-spin" /> : <Trash2 className="size-4" />}
            {t('llmGen.delete', 'Excluir')}
          </Button>
        </DialogFooter>
      </Dialog>

      <Dialog
        open={planModalOpen}
        onOpenChange={(open) => {
          setPlanModalOpen(open)
          if (!open) setPlanTarget(null)
        }}
        title={t('adminExt.changePlanTitle', 'Alterar plano')}
        description={
          planTarget
            ? t('adminExt.changePlanDesc', 'Novo plano para {{email}}.').replace('{{email}}', planTarget.email)
            : ''
        }
        preventCloseOnLoading={true}
        loading={updatingPlan}
      >
        <DialogContent>
          <div className="grid grid-cols-2 gap-2">
            {PLANS.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setSelectedPlan(p)}
                className={cn(
                  'rounded-lg border px-4 py-3 text-left text-sm font-medium transition-all',
                  selectedPlan === p
                    ? 'border-brand bg-brand/10 text-foreground'
                    : 'border-border text-muted-foreground hover:border-brand/50 hover:text-foreground'
                )}
              >
                <span className={cn('inline-block rounded-full px-2 py-0.5 text-xs font-medium', PLAN_COLORS[p])}>
                  {PLAN_LABELS[p]}
                </span>
              </button>
            ))}
          </div>
        </DialogContent>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => setPlanModalOpen(false)} disabled={updatingPlan}>
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            type="button"
            onClick={() => void handleConfirmPlan()}
            disabled={updatingPlan || (planTarget !== null && selectedPlan === (planTarget.subscription_plan as SubscriptionPlan))}
            className="gap-2"
          >
            {updatingPlan ? <Loader2 className="size-4 animate-spin" /> : null}
            {t('common.save', 'Guardar')}
          </Button>
        </DialogFooter>
      </Dialog>
    </div>
  )
}
