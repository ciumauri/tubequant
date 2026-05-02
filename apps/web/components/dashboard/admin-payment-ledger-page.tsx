'use client'

import { useCallback, useEffect, useState } from 'react'
import {
  adminListPaymentLedger,
  type AdminPaymentLedgerItem,
  type PaymentLedgerStatusFilter,
} from '@/lib/api/admin-payment-ledger'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Loader2, Receipt, ChevronLeft, ChevronRight, Search } from 'lucide-react'
import { toast } from '@/lib/utils/toast'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'

const PAGE_SIZE = 30

function formatBrl(amountDot: string): string {
  const n = parseFloat(String(amountDot).replace(',', '.'))
  if (Number.isNaN(n)) return amountDot
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(n)
}

function formatDt(iso: string | null | undefined): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString('pt-BR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return '—'
  }
}

function statusLabel(status: string): string {
  if (status === 'fulfilled') return t('adminLedger.statusPaid', 'Pago')
  if (status === 'pending') return t('adminLedger.statusPending', 'Pendente')
  return status
}

export function AdminPaymentLedgerPage() {
  useLocale()
  const [items, setItems] = useState<AdminPaymentLedgerItem[]>([])
  const [total, setTotal] = useState(0)
  const [skip, setSkip] = useState(0)
  const [loading, setLoading] = useState(true)
  const [statusFilter, setStatusFilter] = useState<PaymentLedgerStatusFilter>('all')
  const [searchEmail, setSearchEmail] = useState('')
  const [searchDebounced, setSearchDebounced] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')

  useEffect(() => {
    const id = setTimeout(() => setSearchDebounced(searchEmail.trim()), 400)
    return () => clearTimeout(id)
  }, [searchEmail])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const dateFromIso = dateFrom ? `${dateFrom}T00:00:00.000Z` : undefined
      const dateToIso = dateTo ? `${dateTo}T23:59:59.999Z` : undefined
      const res = await adminListPaymentLedger({
        skip,
        limit: PAGE_SIZE,
        payment_status: statusFilter,
        search_email: searchDebounced || undefined,
        date_from: dateFromIso,
        date_to: dateToIso,
      })
      setItems(res.items)
      setTotal(res.total)
    } catch (e) {
      toast.error(t('adminLedger.loadError', 'Erro ao carregar pagamentos'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setLoading(false)
    }
  }, [skip, statusFilter, searchDebounced, dateFrom, dateTo])

  useEffect(() => {
    setSkip(0)
  }, [statusFilter, searchDebounced, dateFrom, dateTo])

  useEffect(() => {
    void load()
  }, [load])

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const currentPage = Math.floor(skip / PAGE_SIZE) + 1

  return (
    <div data-slot="admin-payment-ledger" className="flex flex-col gap-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="rounded-lg bg-brand/10 p-2 text-brand">
            <Receipt className="size-6" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Admin
            </p>
            <h2 className="text-lg font-semibold text-foreground">
              {t('adminLedger.title', 'Pagamentos na plataforma')}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground max-w-2xl">
              {t(
                'adminLedger.subtitle',
                'Visão unificada das sessões registradas (PIX, cartão Mercado Pago, Stripe Checkout e PaymentIntent). Os IDs ajudam a cruzar com o painel MP ou Stripe quando necessário.'
              )}
            </p>
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-4 rounded-xl border border-border bg-card p-4">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="space-y-2">
            <Label>{t('adminLedger.filterStatus', 'Estado')}</Label>
            <Select
              value={statusFilter}
              onValueChange={(v) => setStatusFilter(v as PaymentLedgerStatusFilter)}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{t('adminLedger.all', 'Todos')}</SelectItem>
                <SelectItem value="fulfilled">{t('adminLedger.fulfilled', 'Pago')}</SelectItem>
                <SelectItem value="pending">{t('adminLedger.pending', 'Pendente')}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2 sm:col-span-2 lg:col-span-2">
            <Label htmlFor="ledger-email">{t('adminLedger.userEmail', 'Email do utilizador')}</Label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                id="ledger-email"
                type="search"
                placeholder="substring…"
                value={searchEmail}
                onChange={(e) => setSearchEmail(e.target.value)}
                className="pl-9"
              />
            </div>
          </div>
          <div className="grid min-w-0 grid-cols-2 gap-4 sm:col-span-2 lg:col-span-2">
            <div className="min-w-0 space-y-2">
              <Label htmlFor="ledger-df">{t('adminLedger.dateFrom', 'Desde')}</Label>
              <Input
                id="ledger-df"
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                className="min-w-0"
              />
            </div>
            <div className="min-w-0 space-y-2">
              <Label htmlFor="ledger-dt">{t('adminLedger.dateTo', 'Até')}</Label>
              <Input
                id="ledger-dt"
                type="date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                className="min-w-0"
              />
            </div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="outline" size="sm" onClick={() => void load()} disabled={loading}>
            {loading ? <Loader2 className="mr-2 size-4 animate-spin" /> : null}
            {t('adminLedger.refresh', 'Atualizar')}
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              setStatusFilter('all')
              setSearchEmail('')
              setDateFrom('')
              setDateTo('')
            }}
          >
            {t('adminLedger.clearFilters', 'Limpar filtros')}
          </Button>
        </div>
      </div>

      {loading && items.length === 0 ? (
        <div className="flex justify-center py-16">
          <Loader2 className="size-10 animate-spin text-muted-foreground" />
        </div>
      ) : (
        <>
          <div className="overflow-x-auto rounded-lg border border-border">
            <table className="w-full min-w-[1100px] text-sm">
              <thead className="border-b bg-muted/50">
                <tr>
                  <th className="px-3 py-2 text-left font-medium">{t('adminLedger.colWhen', 'Quando')}</th>
                  <th className="px-3 py-2 text-left font-medium">{t('adminLedger.colUser', 'Utilizador')}</th>
                  <th className="px-3 py-2 text-left font-medium">{t('adminLedger.colPlan', 'Plano')}</th>
                  <th className="px-3 py-2 text-left font-medium">{t('adminLedger.colAmount', 'Valor')}</th>
                  <th className="px-3 py-2 text-left font-medium">{t('adminLedger.colGateway', 'Gateway')}</th>
                  <th className="px-3 py-2 text-left font-medium">{t('adminLedger.colChannel', 'Meio')}</th>
                  <th className="px-3 py-2 text-left font-medium">{t('adminLedger.colStatus', 'Estado')}</th>
                  <th className="px-3 py-2 text-left font-medium">{t('adminLedger.colRef', 'Referência')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {items.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-3 py-10 text-center text-muted-foreground">
                      {t('adminLedger.empty', 'Nenhum registo encontrado com estes filtros.')}
                    </td>
                  </tr>
                ) : (
                  items.map((row) => (
                    <tr key={row.session_id} className="hover:bg-muted/30">
                      <td className="whitespace-nowrap px-3 py-2 text-muted-foreground">
                        {formatDt(row.created_at)}
                      </td>
                      <td className="max-w-[200px] truncate px-3 py-2 font-medium" title={row.user_email}>
                        {row.user_email}
                      </td>
                      <td className="px-3 py-2 capitalize">{row.plan_name}</td>
                      <td className="whitespace-nowrap px-3 py-2">{formatBrl(row.amount_brl)}</td>
                      <td className="px-3 py-2">
                        <span
                          className={cn(
                            'inline-flex rounded-full px-2 py-0.5 text-xs font-medium',
                            row.gateway === 'mercado_pago' &&
                              'bg-sky-500/15 text-sky-700 dark:text-sky-400',
                            row.gateway === 'stripe' && 'bg-violet-500/15 text-violet-700 dark:text-violet-400',
                            row.gateway === 'unknown' && 'bg-muted text-muted-foreground'
                          )}
                        >
                          {row.gateway_label}
                        </span>
                      </td>
                      <td className="max-w-[160px] truncate px-3 py-2 text-muted-foreground" title={row.channel_label}>
                        {row.channel_label}
                      </td>
                      <td className="px-3 py-2">{statusLabel(row.status)}</td>
                      <td className="max-w-[220px] truncate px-3 py-2 font-mono text-xs text-muted-foreground">
                        {row.mercado_pago_payment_id && (
                          <span title={`MP ${row.mercado_pago_payment_id}`}>MP {row.mercado_pago_payment_id}</span>
                        )}
                        {row.stripe_payment_intent_id && (
                          <span title={row.stripe_payment_intent_id}>
                            {row.mercado_pago_payment_id ? ' · ' : ''}
                            {row.stripe_payment_intent_id}
                          </span>
                        )}
                        {row.stripe_checkout_session_id && (
                          <span title={row.stripe_checkout_session_id}>
                            {(row.mercado_pago_payment_id || row.stripe_payment_intent_id) ? ' · ' : ''}
                            {row.stripe_checkout_session_id}
                          </span>
                        )}
                        {!row.mercado_pago_payment_id &&
                          !row.stripe_payment_intent_id &&
                          !row.stripe_checkout_session_id &&
                          '—'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {total > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
              <span>
                {t('adminLedger.count', '{{total}} registo(s) · página {{page}} de {{pages}}')
                  .replace('{{total}}', String(total))
                  .replace('{{page}}', String(currentPage))
                  .replace('{{pages}}', String(totalPages))}
              </span>
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setSkip(Math.max(0, skip - PAGE_SIZE))}
                  disabled={skip === 0 || loading}
                  className="gap-1"
                >
                  <ChevronLeft className="size-4" />
                  {t('adminExt.previous', 'Anterior')}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setSkip(skip + PAGE_SIZE)}
                  disabled={skip + PAGE_SIZE >= total || loading}
                  className="gap-1"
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
  )
}
