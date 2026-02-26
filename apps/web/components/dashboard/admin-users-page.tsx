'use client'

import { useState, useEffect, useCallback } from 'react'
import { Shield, Search, Loader2, Trash2, ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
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
import { adminListUsers, adminDeleteUser, type AdminUser, type AdminUserRole } from '@/lib/api/admin-users'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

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
              <table className="w-full min-w-[600px] text-sm">
                <thead>
                  <tr className="border-b border-border bg-surface/50">
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.email', 'Email')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.role', 'Papel')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.plan', 'Plano')}</th>
                    <th className="px-4 py-2 text-left font-medium text-foreground">{t('adminExt.registration', 'Cadastro')}</th>
                    <th className="px-4 py-2 text-right font-medium text-foreground">{t('adminExt.actions', 'Ações')}</th>
                  </tr>
                </thead>
                <tbody>
                  {users.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-foreground-subtle">
                        {t('adminExt.noUsersFound', 'Nenhum usuário encontrado.')}
                      </td>
                    </tr>
                  ) : (
                    users.map((user) => (
                      <tr key={user.id} className="border-b border-border last:border-0">
                        <td className="max-w-[180px] truncate px-4 py-2 font-medium" title={user.email}>
                          {user.email}
                        </td>
                        <td className="px-4 py-2">
                          <Badge variant={user.role === 'ADMIN' ? 'default' : 'secondary'} className="text-xs">
                            {getRoleLabels(t)[user.role]}
                          </Badge>
                        </td>
                        <td className="px-4 py-2 text-foreground-subtle">{user.subscription_plan}</td>
                        <td className="px-4 py-2 text-foreground-subtle whitespace-nowrap">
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
                    ))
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
    </div>
  )
}
