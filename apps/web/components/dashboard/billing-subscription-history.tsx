'use client'

import { Loader2 } from 'lucide-react'
import { formatPlanPriceBrl, type BillingMeDto } from '@/lib/api/billing'
import { t } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'

type Mode = 'full' | 'payments-only'

export function BillingSubscriptionHistory({
  billingMe,
  loading,
  mode = 'full',
  className,
}: {
  billingMe: BillingMeDto | null
  loading: boolean
  mode?: Mode
  className?: string
}) {
  const showSummary = mode === 'full'

  if (loading) {
    return (
      <div className={cn('flex justify-center py-6', className)}>
        <Loader2 className="size-7 animate-spin text-muted-foreground" />
      </div>
    )
  }

  if (!billingMe) {
    return (
      <p className={cn('text-sm text-muted-foreground', className)}>
        {t('billing.subscriptionLoadError', 'Não foi possível carregar a assinatura.')}
      </p>
    )
  }

  return (
    <div className={cn('space-y-4', className)}>
      {showSummary ? (
        <div className="flex flex-wrap gap-4 text-sm">
          <div>
            <span className="text-muted-foreground">{t('billing.currentPlan', 'Plano atual')}: </span>
            <span className="font-medium capitalize">{billingMe.subscription.plan}</span>
          </div>
          <div>
            <span className="text-muted-foreground">{t('billing.launchSlots', 'Slots de lançamentos')}: </span>
            <span className="font-medium">{billingMe.subscription.launch_slots_max}</span>
          </div>
          {billingMe.subscription.trial_active && billingMe.subscription.trial_ends_at ? (
            <div className="rounded-md border border-primary/30 bg-primary/5 px-2 py-1 text-xs text-brand">
              {t('billing.trialUntil', 'Trial ativo até')}{' '}
              {new Date(billingMe.subscription.trial_ends_at).toLocaleString('pt-BR', {
                dateStyle: 'short',
                timeStyle: 'short',
              })}
            </div>
          ) : null}
        </div>
      ) : null}

      {billingMe.payments.length > 0 ? (
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full min-w-[520px] text-left text-sm">
            <thead className="border-b bg-muted/40">
              <tr>
                <th className="px-3 py-2 font-medium">{t('billing.colDate', 'Data')}</th>
                <th className="px-3 py-2 font-medium">{t('billing.colPlan', 'Plano')}</th>
                <th className="px-3 py-2 font-medium">{t('billing.colAmount', 'Valor')}</th>
                <th className="px-3 py-2 font-medium">{t('billing.colChannel', 'Meio')}</th>
                <th className="px-3 py-2 font-medium">{t('billing.colStatus', 'Estado')}</th>
              </tr>
            </thead>
            <tbody>
              {billingMe.payments.map((row) => (
                <tr key={row.id} className="border-b border-border/60 last:border-0">
                  <td className="whitespace-nowrap px-3 py-2 text-muted-foreground">
                    {new Date(row.created_at).toLocaleString('pt-BR', {
                      dateStyle: 'short',
                      timeStyle: 'short',
                    })}
                  </td>
                  <td className="px-3 py-2 capitalize">{row.plan_name}</td>
                  <td className="px-3 py-2">{formatPlanPriceBrl(row.amount_brl)}</td>
                  <td className="px-3 py-2 text-muted-foreground">{row.channel_label}</td>
                  <td className="px-3 py-2">
                    {row.status === 'fulfilled'
                      ? t('billing.statusPaid', 'Pago')
                      : row.status === 'pending'
                        ? t('billing.statusPending', 'Pendente')
                        : row.status}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">
          {t('billing.noPaymentsYet', 'Ainda não há tentativas de pagamento registadas.')}
        </p>
      )}
    </div>
  )
}
