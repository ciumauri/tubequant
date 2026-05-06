'use client';

import { useCallback, useEffect, useState } from 'react';
import { CreditCard, Loader2, Zap, Shield, Check, Building2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import {
  createCheckoutSession,
  getBillingPaymentConfig,
  DEFAULT_PLAN_PRICES_BRL,
  formatPlanPriceBrl,
  type BillingInterval,
  type PlanName,
  type BillingPaymentConfigDto,
} from '@/lib/api/billing';
import {
  formatAnnualFromMonthlyDot,
  monthlyEquivalentFromAnnualTotalDot,
} from '@/lib/utils/plan-pricing-display';
import { BillingCheckoutMethodDialog } from '@/components/dashboard/billing-checkout-method-dialog';
import { BillingMpPixFlow } from '@/components/dashboard/billing-mp-pix-flow';
import { Link } from '@/components/link';
import { toast } from '@/lib/utils/toast';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';
import { useAuth } from '@/lib/contexts/auth-context';

const PLANS = [
  {
    id: 'starter' as PlanName,
    name: 'Starter',
    period: '/ mês',
    copy: 'Desbloqueie análise profunda e monitorização para 1 canal — ideal para validar e crescer.',
    slots: '1 canal',
    features: [
      'Keyword Analyzer e dados do canal',
      'Starter Wizard e planos de conteúdo',
      'Base sólida antes de escalar',
    ],
    featured: false,
  },
  {
    id: 'creator' as PlanName,
    name: 'Creator',
    period: '/ mês',
    copy: 'O máximo em vendas: 3 canais (Brasil + gringa), ferramentas Creator e suporte prioritário.',
    slots: '3 canais',
    features: [
      '3 canais para monetizar em BRL e USD',
      'Todas as ferramentas Creator + Suno Master Studio',
      'Suporte prioritário para não ficar preso',
    ],
    featured: true,
  },
  {
    id: 'pro' as PlanName,
    name: 'Pro',
    period: '/ mês',
    copy: 'Escala máxima: 10 slots, API e insights avançados — para quem quer volume e prioridade real.',
    slots: '10 canais',
    features: [
      '10 canais e Hybrid Data / API',
      'Suporte dedicado para operações grandes',
      'Prioridade na fila e insights para escalar rápido',
    ],
    featured: false,
  },
];

type PlanRow = (typeof PLANS)[number];

const BILLING_CARD_TIER: Record<PlanName, number> = {
  starter: 0,
  creator: 1,
  pro: 2,
};

/** Tier para comparar com os cartões Starter/Creator/Pro (checkout). Enterprise = acima de Pro. */
function userSelfServeTier(subscriptionPlan: string | undefined | null): number {
  const p = (subscriptionPlan || 'starter').toLowerCase();
  if (p === 'enterprise') return 3;
  if (p === 'pro') return 2;
  if (p === 'creator') return 1;
  return 0;
}

function normalizeSelfServePlanId(subscriptionPlan: string | undefined | null): string {
  const p = (subscriptionPlan || 'starter').toLowerCase();
  if (p === 'free') return 'starter';
  return p;
}

const ENTERPRISE_FEATURES = [
  'billing.enterpriseFeatAlloc',
  'billing.enterpriseFeatSecure',
  'billing.enterpriseFeatSla',
  'billing.enterpriseFeatIntegrations',
] as const;

export function BillingPage() {
  useLocale();
  const { user, refreshUser } = useAuth();
  const [loadingPlan, setLoadingPlan] = useState<PlanName | null>(null);
  const [paymentConfig, setPaymentConfig] = useState<BillingPaymentConfigDto | null>(null);
  const [planPricesDot, setPlanPricesDot] =
    useState<Record<PlanName, string>>(DEFAULT_PLAN_PRICES_BRL);
  const [pixFlow, setPixFlow] = useState<{ plan: PlanName; title: string } | null>(null);
  const [checkoutPlan, setCheckoutPlan] = useState<PlanRow | null>(null);
  const [billingPeriod, setBillingPeriod] = useState<BillingInterval>('year');

  const pixMpAvailable =
    !!paymentConfig?.pix?.enabled && paymentConfig.pix.provider === 'mercado_pago';

  const userTier = userSelfServeTier(user?.subscription_plan);
  const normalizedPlanId = normalizeSelfServePlanId(user?.subscription_plan);

  const chargeAmountDot = useCallback(
    (planId: PlanName) => {
      const monthlyDot = planPricesDot[planId];
      if (billingPeriod === 'month') return monthlyDot;
      const annual = formatAnnualFromMonthlyDot(monthlyDot, 10);
      return annual?.annualDot ?? monthlyDot;
    },
    [billingPeriod, planPricesDot]
  );

  const closePixFlow = useCallback(() => setPixFlow(null), []);
  const onPixPaid = useCallback(() => {
    void refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    let cancelled = false;
    void getBillingPaymentConfig()
      .then((c) => {
        if (cancelled) return;
        setPaymentConfig(c);
        if (c.plan_prices_brl) {
          setPlanPricesDot({
            starter: c.plan_prices_brl.starter,
            creator: c.plan_prices_brl.creator,
            pro: c.plan_prices_brl.pro,
          });
        }
      })
      .catch(() => {
        /* opcional: falha silenciosa; Stripe continua disponível */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleCheckout = async (planName: PlanName) => {
    setLoadingPlan(planName);
    try {
      const { url } = await createCheckoutSession(planName, billingPeriod);
      if (url) window.location.href = url;
      else toast.error(t('billing.checkoutError', 'Erro ao obter link de pagamento'));
    } catch (e) {
      toast.error(
        e instanceof Error ? e.message : t('billing.checkoutError', 'Erro ao criar checkout')
      );
    } finally {
      setLoadingPlan(null);
    }
  };

  /** Clique em Assinar: sem fricção se só Stripe; com PIX disponível abre escolha do meio. */
  const handleAssinarClick = (plan: PlanRow) => {
    if (!pixMpAvailable) {
      void handleCheckout(plan.id);
      return;
    }
    setCheckoutPlan(plan);
  };

  const chooseStripeForPending = () => {
    if (!checkoutPlan) return;
    void handleCheckout(checkoutPlan.id);
  };

  const choosePixForPending = () => {
    if (!checkoutPlan) return;
    setPixFlow({ plan: checkoutPlan.id, title: checkoutPlan.name });
  };

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 pb-10">
      <header className="flex flex-col gap-3 border-b border-border/80 pb-5 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
        <div className="min-w-0 space-y-1 text-center sm:text-left">
          <p className="text-xs font-medium uppercase tracking-wide text-brand">
            {t('billing.badge', 'Planos TubeQuant')}
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            {t('billing.title', 'Planos e preços')}
          </h1>
          <p className="text-sm text-muted-foreground sm:max-w-xl">
            {t(
              'billing.subtitle',
              'Escolha o plano ideal e libere mais slots para faturar em dólar.'
            )}
          </p>
        </div>
        <p className="shrink-0 text-center text-xs leading-relaxed text-muted-foreground sm:max-w-[220px] sm:text-right">
          {t('billing.historyInProfile', 'Assinatura e histórico de pagamentos:')}{' '}
          <Link
            href="/dashboard/settings"
            className="font-medium text-brand underline-offset-4 hover:underline"
          >
            {t('billing.historyInProfileLink', 'Configurações → Perfil')}
          </Link>
        </p>
      </header>

      <div className="flex flex-col items-center gap-2 sm:items-start">
        <p className="text-center text-sm text-muted-foreground sm:text-left">
          {t(
            'billing.billingPeriodIntro',
            'Pague mês a mês ou antecipe o ano com desconto (10× o mensal).'
          )}
        </p>
        <div
          className="inline-flex h-10 items-center rounded-lg bg-muted p-1"
          role="group"
          aria-label={t('billing.billingPeriodAria', 'Período de cobrança')}
        >
          <button
            type="button"
            className={cn(
              'relative rounded-md px-4 py-1.5 pl-5 pr-4 text-sm font-medium transition-all',
              billingPeriod === 'year'
                ? 'bg-background text-foreground shadow-sm ring-1 ring-primary/35'
                : 'text-muted-foreground hover:text-foreground'
            )}
            onClick={() => setBillingPeriod('year')}
          >
            <span
              className="pointer-events-none absolute -left-0.5 -top-2 z-10 -rotate-12 select-none rounded-md bg-primary px-1.5 py-0.5 text-[10px] font-bold leading-none text-primary-foreground shadow-md"
              aria-hidden
            >
              {t('billing.yearlyDiscountBadge', '−20%')}
            </span>
            {t('billing.billingYearly', 'Anual')}
          </button>
          <button
            type="button"
            className={cn(
              'rounded-md px-4 py-1.5 text-sm font-medium transition-all',
              billingPeriod === 'month'
                ? 'bg-background text-foreground shadow-sm'
                : 'text-muted-foreground hover:text-foreground'
            )}
            onClick={() => setBillingPeriod('month')}
          >
            {t('billing.billingMonthly', 'Mensal')}
          </button>
        </div>
      </div>

      <BillingCheckoutMethodDialog
        open={checkoutPlan !== null}
        onOpenChange={(open) => {
          if (!open) setCheckoutPlan(null);
        }}
        planName={checkoutPlan?.name ?? ''}
        amountDot={checkoutPlan ? chargeAmountDot(checkoutPlan.id) : '0'}
        billingInterval={billingPeriod}
        onChooseStripe={chooseStripeForPending}
        onChoosePix={choosePixForPending}
        disabled={!!loadingPlan}
      />

      {pixFlow && pixMpAvailable ? (
        <BillingMpPixFlow
          planId={pixFlow.plan}
          planTitle={pixFlow.title}
          transactionAmountBrl={chargeAmountDot(pixFlow.plan)}
          billingInterval={billingPeriod}
          defaultEmail={user?.email ?? ''}
          onClose={closePixFlow}
          onPaid={onPixPaid}
        />
      ) : null}

      <section className="grid items-stretch gap-4 sm:grid-cols-3 sm:gap-5">
        {PLANS.map((plan) => {
          const monthlyDot = planPricesDot[plan.id];
          const annual = formatAnnualFromMonthlyDot(monthlyDot, 10);
          const equivMonthDot =
            annual?.annualDot != null
              ? monthlyEquivalentFromAnnualTotalDot(annual.annualDot)
              : null;
          const displayDot =
            billingPeriod === 'month'
              ? monthlyDot
              : (equivMonthDot ?? annual?.annualDot ?? monthlyDot);
          const periodLabel = plan.period;
          return (
            <div
              key={plan.id}
              className={cn(
                'flex min-h-[340px] flex-col rounded-2xl border bg-card p-5 shadow-sm transition-all duration-300 card-neon sm:min-h-[400px]',
                plan.featured
                  ? 'relative z-1 border-emerald-500/70 shadow-[0_0_32px_-8px_rgba(16,185,129,0.45)] ring-2 ring-emerald-400/45 sm:scale-[1.03] sm:p-6'
                  : 'border-border hover:border-primary/25 hover:shadow-(--neon-glow-strong)'
              )}
            >
              {plan.featured ? (
                <div className="-mx-5 -mt-5 mb-3 rounded-t-2xl bg-linear-to-r from-emerald-600 to-emerald-500 px-3 py-2.5 text-center text-xs font-bold uppercase tracking-wide text-white shadow-md sm:-mx-6 sm:-mt-6">
                  {t('billing.mostPopular', 'O MAIS VENDIDO')}
                </div>
              ) : null}

              <div className="flex items-center gap-2">
                <div
                  className={cn(
                    'flex h-9 w-9 shrink-0 items-center justify-center rounded-lg',
                    plan.featured ? 'bg-emerald-600 text-white' : 'bg-primary/15 text-brand'
                  )}
                >
                  <Zap className="size-5" />
                </div>
                <h2 className="text-lg font-semibold text-foreground">{plan.name}</h2>
              </div>

              {(() => {
                const cardTier = BILLING_CARD_TIER[plan.id];
                const isCurrent = normalizedPlanId === plan.id;
                const canUpgradeToCard = userTier < 3 && cardTier > userTier;
                const disabled = !!loadingPlan || isCurrent || !canUpgradeToCard;
                let btnLabel = t('billing.choosePlan', 'Assinar');
                if (isCurrent) btnLabel = t('billing.currentPlan', 'Plano atual');
                else if (!canUpgradeToCard)
                  btnLabel = t('billing.planUnavailableShort', 'Indisponível');

                return (
                  <Button
                    className="mt-4 w-full gap-2 font-semibold"
                    size="lg"
                    variant={plan.featured ? 'default' : 'outline'}
                    onClick={() => handleAssinarClick(plan)}
                    disabled={disabled}
                  >
                    {loadingPlan === plan.id ? (
                      <Loader2 className="size-4 animate-spin" />
                    ) : (
                      <CreditCard className="size-4 opacity-80" />
                    )}
                    {btnLabel}
                  </Button>
                );
              })()}

              <div className="mt-4">
                {billingPeriod === 'year' ? (
                  <p className="text-sm text-muted-foreground line-through decoration-muted-foreground/80">
                    {formatPlanPriceBrl(monthlyDot)}
                    <span className="font-normal">{plan.period}</span>
                  </p>
                ) : null}
                <p className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
                  {formatPlanPriceBrl(displayDot)}
                  <span className="text-sm font-normal text-muted-foreground">{periodLabel}</span>
                </p>
              </div>
              {billingPeriod === 'year' && annual ? (
                <p className="mt-1 text-xs leading-snug text-muted-foreground">
                  {t(
                    'billing.yearlyOneTimeCharge',
                    'Total no pagamento: {{total}} (cobrança única anual).'
                  ).replace('{{total}}', annual.formatted)}
                </p>
              ) : null}
              <p className="mt-2 text-xs font-medium text-brand">{plan.slots}</p>
              <p className="mt-2 line-clamp-4 text-xs leading-snug text-muted-foreground sm:text-sm">
                {plan.copy}
              </p>

              {plan.features && plan.features.length > 0 ? (
                <ul className="mt-3 flex-1 space-y-1.5">
                  {plan.features.map((f, i) => (
                    <li
                      key={i}
                      className="flex items-start gap-2 text-xs text-foreground sm:text-sm"
                    >
                      <Check className="mt-0.5 size-3.5 shrink-0 text-brand sm:size-4" />
                      <span className="leading-tight">{f}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="flex-1" />
              )}
            </div>
          );
        })}
      </section>

      <section
        className="rounded-2xl border border-primary/30 bg-card bg-[radial-gradient(ellipse_at_top,rgba(59,130,246,0.14),transparent_55%)] p-6 shadow-[0_0_48px_-16px_rgba(59,130,246,0.2)] sm:p-8"
        aria-labelledby="billing-enterprise-heading"
      >
        <div className="flex flex-col gap-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
            <div className="flex min-w-0 flex-1 items-start gap-3">
              <div className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary/15 text-brand">
                <Building2 className="size-6" />
              </div>
              <div className="min-w-0 space-y-1">
                <h2
                  id="billing-enterprise-heading"
                  className="text-xl font-bold tracking-tight text-foreground sm:text-2xl"
                >
                  {t('billing.enterpriseTitle', 'Enterprise')}
                </h2>
                <p className="text-base font-semibold text-muted-foreground">
                  {t('billing.enterpriseCustom', 'Sob consulta')}
                </p>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {t(
                    'billing.enterpriseSubtitle',
                    'Para agências, equipes e operações que precisam de slots, API e suporte alinhados ao seu volume.'
                  )}
                </p>
              </div>
            </div>
            <Button
              asChild
              variant="outline"
              size="lg"
              className="w-full shrink-0 border-border/80 bg-background/60 px-6 font-semibold sm:w-auto sm:self-start"
            >
              <Link href="/contact">{t('billing.enterpriseContactBtn', 'Falar com vendas')}</Link>
            </Button>
          </div>

          <div>
            <p className="mb-3 text-xs font-medium uppercase tracking-wide text-muted-foreground">
              {t('billing.enterpriseIncludes', 'Tudo no Pro, e mais:')}
            </p>
            <ul className="grid gap-3 sm:grid-cols-2">
              {ENTERPRISE_FEATURES.map((key) => (
                <li key={key} className="flex items-start gap-2.5 text-sm text-foreground">
                  <Check className="mt-0.5 size-4 shrink-0 text-brand" />
                  <span className="leading-snug">
                    {t(
                      key,
                      key === 'billing.enterpriseFeatAlloc'
                        ? 'Créditos e slots sob medida'
                        : key === 'billing.enterpriseFeatSecure'
                          ? 'Modelos e dados com governança reforçada'
                          : key === 'billing.enterpriseFeatSla'
                            ? 'Suporte com SLA acordado'
                            : 'Integrações e dados híbridos personalizados'
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <footer className="rounded-xl border border-border/80 bg-muted/15 px-4 py-4 text-center card-neon">
        <div className="flex flex-wrap items-center justify-center gap-2 text-muted-foreground">
          <Shield className="size-4 shrink-0" />
          <span className="text-xs font-medium sm:text-sm">
            {pixMpAvailable
              ? t(
                  'billing.trustBothGateways',
                  'Pagamento seguro: cartão via Stripe ou PIX via Mercado Pago.'
                )
              : t('billing.securePayment', 'Pagamento seguro processado pelo Stripe.')}
          </span>
        </div>
        <p className="mx-auto mt-2 max-w-lg text-[11px] leading-relaxed text-muted-foreground sm:text-xs">
          {t(
            'billing.trustCopy',
            'Cancele quando quiser. Seus dados protegidos. Fature em dólar com os mesmos recursos dos grandes criadores.'
          )}
        </p>
      </footer>
    </div>
  );
}
