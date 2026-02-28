'use client'

import { useEffect, useState, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import {
  adminListUsers,
  adminDeleteUser,
  adminUpdateUserPlan,
  type AdminUser,
  type SubscriptionPlan,
  PLAN_LABELS,
} from '@/lib/api/admin-users'
import { toast } from '@/lib/utils/toast'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Dialog } from '@/components/ui/dialog'
import { Loader2, Trash2, Search, ChevronLeft, ChevronRight, ShieldCheck } from 'lucide-react'

const PLANS: SubscriptionPlan[] = ['starter', 'creator', 'pro', 'enterprise']

const PLAN_COLORS: Record<SubscriptionPlan, string> = {
  starter:    'bg-muted text-muted-foreground',
  creator:    'bg-blue-500/15 text-blue-600 dark:text-blue-400',
  pro:        'bg-purple-500/15 text-purple-600 dark:text-purple-400',
  enterprise: 'bg-amber-500/15 text-amber-600 dark:text-amber-400',
}

const PAGE_SIZE = 20

export default function AdminUsersPage() {
  const { user, isLoading } = useAuth()
  const router = useRouter()

  const [users, setUsers] = useState<AdminUser[]>([])
  const [total, setTotal] = useState(0)
  const [skip, setSkip] = useState(0)
  const [loading, setLoading] = useState(true)
  const [searchEmail, setSearchEmail] = useState('')
  const [searchInput, setSearchInput] = useState('')

  // Delete
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null)
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)

  // Change plan
  const [planTarget, setPlanTarget] = useState<AdminUser | null>(null)
  const [planModalOpen, setPlanModalOpen] = useState(false)
  const [selectedPlan, setSelectedPlan] = useState<SubscriptionPlan>('starter')
  const [updatingPlan, setUpdatingPlan] = useState(false)

  useEffect(() => {
    if (!isLoading && !user) router.replace('/login')
    if (!isLoading && user && user.role !== 'ADMIN') router.replace('/dashboard')
  }, [user, isLoading, router])

  const fetchUsers = useCallback(() => {
    if (!user) return
    setLoading(true)
    adminListUsers({ skip, limit: PAGE_SIZE, search_email: searchEmail || undefined })
      .then((data) => { setUsers(data.items); setTotal(data.total) })
      .catch(() => toast.error('Erro ao carregar usuários'))
      .finally(() => setLoading(false))
  }, [user, skip, searchEmail])

  useEffect(() => { fetchUsers() }, [fetchUsers])

  const handleSearch = () => {
    setSkip(0)
    setSearchEmail(searchInput.trim())
  }

  // ── Delete ──────────────────────────────────────────────
  const openDeleteModal = (u: AdminUser) => {
    setDeleteTarget(u)
    setDeleteConfirmOpen(true)
  }

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await adminDeleteUser(deleteTarget.id)
      toast.success('Usuário excluído.')
      setDeleteConfirmOpen(false)
      setDeleteTarget(null)
      fetchUsers()
    } catch (e) {
      toast.error('Erro ao excluir', { description: e instanceof Error ? e.message : undefined })
    } finally {
      setDeleting(false)
    }
  }

  // ── Change plan ─────────────────────────────────────────
  const openPlanModal = (u: AdminUser) => {
    setPlanTarget(u)
    setSelectedPlan(u.subscription_plan as SubscriptionPlan)
    setPlanModalOpen(true)
  }

  const handleConfirmPlan = async () => {
    if (!planTarget) return
    setUpdatingPlan(true)
    try {
      const updated = await adminUpdateUserPlan(planTarget.id, selectedPlan)
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? { ...u, subscription_plan: updated.subscription_plan } : u)))
      toast.success(`Plano alterado para ${PLAN_LABELS[selectedPlan]}.`)
      setPlanModalOpen(false)
      setPlanTarget(null)
    } catch (e) {
      toast.error('Erro ao alterar plano', { description: e instanceof Error ? e.message : undefined })
    } finally {
      setUpdatingPlan(false)
    }
  }

  const totalPages = Math.ceil(total / PAGE_SIZE)
  const currentPage = Math.floor(skip / PAGE_SIZE) + 1

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    )
  }

  if (!user || user.role !== 'ADMIN') return null

  return (
    <DashboardShell>
      <div className="space-y-6">

        {/* Header + busca */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-foreground">Usuários</h2>
            {!loading && (
              <p className="text-sm text-muted-foreground">{total} usuário{total !== 1 ? 's' : ''} encontrado{total !== 1 ? 's' : ''}</p>
            )}
          </div>
          <div className="flex gap-2">
            <Input
              placeholder="Buscar por e-mail…"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              className="w-64"
            />
            <Button type="button" variant="outline" onClick={handleSearch} className="gap-2">
              <Search className="size-4" />
              Buscar
            </Button>
          </div>
        </div>

        {/* Tabela */}
        {loading ? (
          <div className="flex justify-center py-16">
            <Loader2 className="size-8 animate-spin text-brand" />
          </div>
        ) : users.length === 0 ? (
          <p className="py-16 text-center text-muted-foreground">Nenhum usuário encontrado.</p>
        ) : (
          <div className="rounded-xl border border-border overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-muted/50 text-muted-foreground">
                <tr>
                  <th className="px-4 py-3 text-left font-medium">E-mail</th>
                  <th className="px-4 py-3 text-left font-medium">Role</th>
                  <th className="px-4 py-3 text-left font-medium">Plano</th>
                  <th className="px-4 py-3 text-left font-medium">Criado em</th>
                  <th className="px-4 py-3 text-right font-medium">Ações</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {users.map((u) => {
                  const plan = u.subscription_plan as SubscriptionPlan
                  const createdAt = new Date(u.created_at).toLocaleDateString('pt-BR', {
                    day: '2-digit', month: 'short', year: 'numeric',
                  })
                  return (
                    <tr key={u.id} className="hover:bg-muted/30 transition-colors">
                      <td className="px-4 py-3 text-foreground font-medium truncate max-w-[220px]">
                        {u.email}
                      </td>
                      <td className="px-4 py-3">
                        <span className={cn(
                          'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium',
                          u.role === 'ADMIN' ? 'bg-red-500/15 text-red-600 dark:text-red-400' : 'bg-muted text-muted-foreground'
                        )}>
                          {u.role === 'ADMIN' && <ShieldCheck className="size-3" />}
                          {u.role}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          onClick={() => openPlanModal(u)}
                          className={cn(
                            'rounded-full px-2 py-0.5 text-xs font-medium transition-opacity hover:opacity-70 cursor-pointer',
                            PLAN_COLORS[plan] ?? 'bg-muted text-muted-foreground'
                          )}
                          title="Clique para alterar o plano"
                        >
                          {PLAN_LABELS[plan] ?? plan}
                        </button>
                      </td>
                      <td className="px-4 py-3 text-muted-foreground">{createdAt}</td>
                      <td className="px-4 py-3 text-right">
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="size-8 text-muted-foreground hover:text-destructive"
                          onClick={() => openDeleteModal(u)}
                          disabled={u.id === user.id || u.role === 'ADMIN'}
                          title={u.role === 'ADMIN' ? 'Não é possível excluir admins' : 'Excluir usuário'}
                        >
                          <Trash2 className="size-4" />
                        </Button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Paginação */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between">
            <p className="text-sm text-muted-foreground">
              Página {currentPage} de {totalPages}
            </p>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setSkip(Math.max(0, skip - PAGE_SIZE))}
                disabled={skip === 0}
                className="gap-1"
              >
                <ChevronLeft className="size-4" /> Anterior
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setSkip(skip + PAGE_SIZE)}
                disabled={skip + PAGE_SIZE >= total}
                className="gap-1"
              >
                Próxima <ChevronRight className="size-4" />
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* Modal: excluir usuário */}
      <Dialog
        open={deleteConfirmOpen}
        onOpenChange={(open) => { setDeleteConfirmOpen(open); if (!open) setDeleteTarget(null) }}
        title="Excluir usuário?"
        description={`O usuário "${deleteTarget?.email}" será excluído permanentemente. Esta ação não pode ser desfeita.`}
        loading={deleting}
      >
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={() => setDeleteConfirmOpen(false)} disabled={deleting}>
            Cancelar
          </Button>
          <Button
            type="button"
            variant="outline"
            className="gap-2 border-destructive text-destructive hover:bg-destructive/10"
            onClick={handleConfirmDelete}
            disabled={deleting}
          >
            {deleting && <Loader2 className="size-4 animate-spin" />}
            Sim, excluir
          </Button>
        </div>
      </Dialog>

      {/* Modal: alterar plano */}
      <Dialog
        open={planModalOpen}
        onOpenChange={(open) => { setPlanModalOpen(open); if (!open) setPlanTarget(null) }}
        title="Alterar plano"
        description={`Selecione o novo plano para ${planTarget?.email}.`}
        loading={updatingPlan}
      >
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-2">
            {PLANS.map((plan) => (
              <button
                key={plan}
                type="button"
                onClick={() => setSelectedPlan(plan)}
                className={cn(
                  'rounded-lg border px-4 py-3 text-sm font-medium transition-all text-left',
                  selectedPlan === plan
                    ? 'border-brand bg-brand/10 text-foreground'
                    : 'border-border text-muted-foreground hover:border-brand/50 hover:text-foreground'
                )}
              >
                <span className={cn(
                  'inline-block rounded-full px-2 py-0.5 text-xs font-medium',
                  PLAN_COLORS[plan]
                )}>
                  {PLAN_LABELS[plan]}
                </span>
              </button>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setPlanModalOpen(false)} disabled={updatingPlan}>
              Cancelar
            </Button>
            <Button
              type="button"
              onClick={handleConfirmPlan}
              disabled={updatingPlan || selectedPlan === (planTarget?.subscription_plan as SubscriptionPlan)}
              className="gap-2"
            >
              {updatingPlan && <Loader2 className="size-4 animate-spin" />}
              Salvar
            </Button>
          </div>
        </div>
      </Dialog>
    </DashboardShell>
  )
}
