'use client'

import { useState } from 'react'
import { CreditCard, Loader2, Zap } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { createCheckoutSession, type PlanName } from '@/lib/api/billing'
import { toast } from '@/lib/utils/toast'
import { t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'

const PLANS = [
  {
    id: 'starter' as PlanName,
    name: 'Starter',
    price: 'R$ 47',
    period: '/ mês',
    copy: 'Valide seu primeiro canal. Ideal para iniciantes.',
    slots: '1 canal',
    featured: false,
  },
  {
    id: 'creator' as PlanName,
    name: 'Creator',
    price: 'R$ 97',
    period: '/ mês',
    copy: 'O MAIS VENDIDO: 3 Canais. 1 p/ Brasil + 2 p/ Gringa. Triplique seu faturamento.',
    slots: '3 canais',
    featured: true,
  },
  {
    id: 'pro' as PlanName,
    name: 'Pro',
    price: 'R$ 197',
    period: '/ mês',
    copy: 'Escala Máxima. 10 Canais. Suporte para faturar alto em dólar.',
    slots: '10 canais',
    featured: false,
  },
]

export function BillingPage() {
  useLocale()
  const [loadingPlan, setLoadingPlan] = useState<PlanName | null>(null)

  const handleCheckout = async (planName: PlanName) => {
    setLoadingPlan(planName)
    try {
      const { url } = await createCheckoutSession(planName)
      if (url) window.location.href = url
      else toast.error(t('billing.checkoutError', 'Erro ao obter link de pagamento'))
    } catch (e) {
      toast.error(e instanceof Error ? e.message : t('billing.checkoutError', 'Erro ao criar checkout'))
    } finally {
      setLoadingPlan(null)
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-foreground">
          {t('billing.title', 'Planos e preços')}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {t('billing.subtitle', 'Escolha o plano ideal e libere mais slots para faturar em dólar.')}
        </p>
      </div>

      <div className="grid gap-6 sm:grid-cols-3">
        {PLANS.map((plan) => (
          <div
            key={plan.id}
            className={cn(
              'relative flex flex-col rounded-2xl border bg-card p-6 shadow-sm transition-shadow hover:shadow-md',
              plan.featured
                ? 'border-primary ring-2 ring-primary/20 dark:ring-primary/30'
                : 'border-border'
            )}
          >
            {plan.featured && (
              <div className="absolute -top-3 left-1/2 -translate-x-1/2">
                <span className="rounded-full bg-primary px-3 py-0.5 text-xs font-semibold text-primary-foreground">
                  {t('billing.mostPopular', 'O MAIS VENDIDO')}
                </span>
              </div>
            )}
            <div className="flex items-center gap-2">
              <Zap className="size-5 text-primary" />
              <h2 className="text-lg font-semibold text-foreground">{plan.name}</h2>
            </div>
            <p className="mt-2 text-2xl font-bold text-foreground">
              {plan.price}
              <span className="text-sm font-normal text-muted-foreground">{plan.period}</span>
            </p>
            <p className="mt-2 text-sm text-muted-foreground">{plan.copy}</p>
            <p className="mt-1 text-xs text-muted-foreground">{plan.slots}</p>
            <div className="mt-6 flex-1" />
            <Button
              className="w-full gap-2"
              variant={plan.featured ? 'default' : 'outline'}
              onClick={() => handleCheckout(plan.id)}
              disabled={!!loadingPlan}
            >
              {loadingPlan === plan.id ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <CreditCard className="size-4" />
              )}
              {t('billing.choosePlan', 'Assinar')}
            </Button>
          </div>
        ))}
      </div>

      <p className="text-center text-xs text-muted-foreground">
        {t('billing.securePayment', 'Pagamento seguro processado pelo Stripe.')}
      </p>
    </div>
  )
}
