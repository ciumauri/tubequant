'use client'

import { useCallback, useEffect, useState } from 'react'
import { CreditCard, Loader2, Zap, Shield, Check, Wallet, History } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import {
  createCheckoutSession,
  getBillingPaymentConfig,
  getBillingMe,
  DEFAULT_PLAN_PRICES_BRL,
  type PlanName,
  type BillingPaymentConfigDto,
  type BillingMeDto,
} from '@/lib/api/billing'
import { BillingMpPixFlow } from '@/components/dashboard/billing-mp-pix-flow'
import { toast } from '@/lib/utils/toast'
import { t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'
import { useAuth } from '@/lib/contexts/auth-context'

function formatBrlFromDot(amountDot: string): string {
  const n = parseFloat(String(amountDot).replace(',', '.'))
  if (Number.isNaN(n)) return `R$ ${amountDot}`
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(n)
}

const PLANS = [
  {
    id: 'starter' as PlanName,
    name: 'Starter',
    period: '/ mês',
    copy: 'Valide seu primeiro canal. Ideal para iniciantes.',
    slots: '1 canal',
    features: ['1 canal no radar', 'Keyword Analyzer', 'Starter Wizard'],
    featured: false,
  },
  {
    id: 'creator' as PlanName,
    name: 'Creator',
    period: '/ mês',
    copy: 'O MAIS VENDIDO: 3 Canais. 1 p/ Brasil + 2 p/ Gringa. Triplique seu faturamento.',
    slots: '3 canais',
    features: ['3 canais (Brasil + gringa)', 'Todas as ferramentas Creator', 'Suno Master Studio', 'Suporte prioritário'],
    featured: true,
  },
  {
    id: 'pro' as PlanName,
    name: 'Pro',
    period: '/ mês',
    copy: 'Escala Máxima. 10 Canais. Suporte para faturar alto em dólar.',
    slots: '10 canais',
    features: ['10 canais', 'Tudo do Creator', 'Insights avançados', 'Suporte dedicado'],
    featured: false,
  },
]

export function BillingPage() {
  useLocale()
  const { user, refreshUser } = useAuth()
  const [loadingPlan, setLoadingPlan] = useState<PlanName | null>(null)
  const [paymentConfig, setPaymentConfig] = useState<BillingPaymentConfigDto | null>(null)
  const [planPricesDot, setPlanPricesDot] =
    useState<Record<PlanName, string>>(DEFAULT_PLAN_PRICES_BRL)
  const [payChannel, setPayChannel] = useState<'stripe' | 'pix'>('stripe')
  const [pixFlow, setPixFlow] = useState<{ plan: PlanName; title: string } | null>(null)
  const [billingMe, setBillingMe] = useState<BillingMeDto | null>(null)
  const [billingMeLoading, setBillingMeLoading] = useState(true)

  const pixMpAvailable =
    !!paymentConfig?.pix?.enabled && paymentConfig.pix.provider === 'mercado_pago'

  const closePixFlow = useCallback(() => setPixFlow(null), [])
  const onPixPaid = useCallback(() => {
    void refreshUser()
    void getBillingMe()
      .then(setBillingMe)
      .catch(() => {
        /* ignorar */
      })
  }, [refreshUser])

  const loadBillingMe = useCallback(() => {
    setBillingMeLoading(true)
    void getBillingMe()
      .then((d) => setBillingMe(d))
      .catch(() => setBillingMe(null))
      .finally(() => setBillingMeLoading(false))
  }, [])

  useEffect(() => {
    loadBillingMe()
  }, [loadBillingMe])

  useEffect(() => {
    let cancelled = false
    void getBillingPaymentConfig()
      .then((c) => {
        if (cancelled) return
        setPaymentConfig(c)
        if (c.plan_prices_brl) {
          setPlanPricesDot({
            starter: c.plan_prices_brl.starter,
            creator: c.plan_prices_brl.creator,
            pro: c.plan_prices_brl.pro,
          })
        }
      })
      .catch(() => {
        /* opcional: falha silenciosa; Stripe continua disponível */
      })
    return () => {
      cancelled = true
    }
  }, [])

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

  const handleChoosePlan = (plan: (typeof PLANS)[number]) => {
    if (pixMpAvailable && payChannel === 'pix') {
      setPixFlow({ plan: plan.id, title: plan.name })
      return
    }
    void handleCheckout(plan.id)
  }

  return (
    <div className="mx-auto max-w-5xl space-y-12 pb-12">
      {/* Hero / Landing header */}
      <section className="relative overflow-hidden rounded-2xl border bg-card p-8 text-center sm:p-10 md:p-12 card-neon">
        <div className="absolute inset-0 bg-gradient-to-b from-primary/5 to-transparent pointer-events-none" />
        <div className="relative">
          <div className="inline-flex items-center gap-2 rounded-full border border-primary/30 bg-primary/10 px-4 py-1.5 text-xs font-medium text-brand mb-6">
            <Zap className="size-3.5" />
            {t('billing.badge', 'Planos TubeQuant')}
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
            {t('billing.title', 'Planos e preços')}
          </h1>
          <p className="mx-auto mt-3 max-w-xl text-base text-muted-foreground sm:text-lg">
            {t('billing.subtitle', 'Escolha o plano ideal e libere mais slots para faturar em dólar.')}
          </p>

          {pixMpAvailable ? (
            <div className="mx-auto mt-8 flex max-w-md flex-wrap items-center justify-center gap-2">
              <Button
                type="button"
                size="sm"
                variant={payChannel === 'stripe' ? 'default' : 'outline'}
                className="gap-2"
                onClick={() => {
                  setPayChannel('stripe')
                  setPixFlow(null)
                }}
              >
                <CreditCard className="size-4" />
                {t('billing.payStripe', 'Cartão (Stripe)')}
              </Button>
              <Button
                type="button"
                size="sm"
                variant={payChannel === 'pix' ? 'default' : 'outline'}
                className="gap-2"
                onClick={() => {
                  setPayChannel('pix')
                }}
              >
                <Wallet className="size-4" />
                {t('billing.payPix', 'PIX')}
              </Button>
            </div>
          ) : null}
        </div>
      </section>

      <section className="rounded-2xl border bg-card p-6 shadow-sm card-neon">
        <div className="flex items-center gap-2 text-foreground">
          <History className="size-5 text-brand" />
          <h2 className="text-lg font-semibold">
            {t('billing.mySubscription', 'Assinatura e histórico')}
          </h2>
        </div>
        {billingMeLoading ? (
          <div className="mt-4 flex justify-center py-6">
            <Loader2 className="size-7 animate-spin text-muted-foreground" />
          </div>
        ) : billingMe ? (
          <div className="mt-4 space-y-4">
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
            {billingMe.payments.length > 0 ? (
              <div className="overflow-x-auto rounded-lg border">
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
                        <td className="px-3 py-2 text-muted-foreground whitespace-nowrap">
                          {new Date(row.created_at).toLocaleString('pt-BR', {
                            dateStyle: 'short',
                            timeStyle: 'short',
                          })}
                        </td>
                        <td className="px-3 py-2 capitalize">{row.plan_name}</td>
                        <td className="px-3 py-2">{formatBrlFromDot(row.amount_brl)}</td>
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
        ) : (
          <p className="mt-4 text-sm text-muted-foreground">
            {t('billing.subscriptionLoadError', 'Não foi possível carregar a assinatura.')}
          </p>
        )}
      </section>

      {pixFlow && pixMpAvailable ? (
        <BillingMpPixFlow
          planId={pixFlow.plan}
          planTitle={pixFlow.title}
          transactionAmountBrl={planPricesDot[pixFlow.plan]}
          defaultEmail={user?.email ?? ''}
          onClose={closePixFlow}
          onPaid={onPixPaid}
        />
      ) : null}

      {/* Plan cards */}
      <section className="grid gap-6 sm:grid-cols-3">
        {PLANS.map((plan) => (
          <div
            key={plan.id}
            className={cn(
              'relative flex flex-col rounded-2xl border bg-card p-6 shadow-sm transition-all duration-300 card-neon',
              plan.featured
                ? 'ring-2 ring-primary/30 shadow-[var(--neon-glow-strong)] border-primary/50'
                : 'hover:border-primary/30 hover:shadow-[var(--neon-glow-strong)]'
            )}
          >
            {plan.featured && (
              <div className="absolute -top-3 left-1/2 -translate-x-1/2 z-10">
                <span className="rounded-full border border-primary/40 bg-primary px-3 py-1 text-xs font-semibold text-primary-foreground shadow-[0_0_12px_var(--primary-glow)]">
                  {t('billing.mostPopular', 'O MAIS VENDIDO')}
                </span>
              </div>
            )}
            <div className="flex items-center gap-2">
              <div className={cn(
                'flex h-9 w-9 items-center justify-center rounded-lg',
                plan.featured ? 'bg-primary text-primary-foreground' : 'bg-primary/15 text-brand'
              )}>
                <Zap className="size-5" />
              </div>
              <h2 className="text-lg font-semibold text-foreground">{plan.name}</h2>
            </div>
            <p className="mt-4 text-3xl font-bold tracking-tight text-foreground">
              {formatBrlFromDot(planPricesDot[plan.id])}
              <span className="text-sm font-normal text-muted-foreground">{plan.period}</span>
            </p>
            <p className="mt-1 text-xs font-medium text-brand">{plan.slots}</p>
            <p className="mt-3 text-sm text-muted-foreground">{plan.copy}</p>
            {plan.features && plan.features.length > 0 && (
              <ul className="mt-4 space-y-2 flex-1">
                {plan.features.map((f, i) => (
                  <li key={i} className="flex items-center gap-2 text-sm text-foreground">
                    <Check className="size-4 shrink-0 text-brand" />
                    {f}
                  </li>
                ))}
              </ul>
            )}
            <Button
              className="mt-6 w-full gap-2 font-semibold"
              variant={plan.featured ? 'default' : 'outline'}
              onClick={() => handleChoosePlan(plan)}
              disabled={!!loadingPlan}
            >
              {loadingPlan === plan.id ? (
                <Loader2 className="size-4 animate-spin" />
              ) : payChannel === 'pix' && pixMpAvailable ? (
                <Wallet className="size-4" />
              ) : (
                <CreditCard className="size-4" />
              )}
              {t('billing.choosePlan', 'Assinar')}
            </Button>
          </div>
        ))}
      </section>

      {/* Trust footer */}
      <footer className="flex flex-col items-center gap-4 rounded-xl border bg-muted/20 p-6 text-center card-neon">
        <div className="flex items-center gap-2 text-muted-foreground">
          <Shield className="size-4" />
          <span className="text-sm font-medium">
            {pixMpAvailable && payChannel === 'pix'
              ? t(
                  'billing.securePaymentPix',
                  'PIX via Mercado Pago. Nome e CPF/CNPJ são enviados conforme exigência do gateway.'
                )
              : t('billing.securePayment', 'Pagamento seguro processado pelo Stripe.')}
          </span>
        </div>
        <p className="text-xs text-muted-foreground max-w-md">
          {t('billing.trustCopy', 'Cancele quando quiser. Seus dados protegidos. Fature em dólar com os mesmos recursos dos grandes criadores.')}
        </p>
      </footer>
    </div>
  )
}
