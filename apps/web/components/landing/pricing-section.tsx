'use client';

import { useState } from 'react';
import { Building2, Check } from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';
import { Link } from '@/components/link';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { usePlanPricesBrl } from '@/lib/hooks/use-plan-prices-brl';
import { formatPlanPriceBrl, type PlanName } from '@/lib/api/billing';
import {
  formatAnnualFromMonthlyDot,
  monthlyEquivalentFromAnnualTotalDot,
} from '@/lib/utils/plan-pricing-display';

const ENTERPRISE_FEATURES = [
  'billing.enterpriseFeatAlloc',
  'billing.enterpriseFeatSecure',
  'billing.enterpriseFeatSla',
  'billing.enterpriseFeatIntegrations',
] as const;

type BillingToggle = 'month' | 'year';

export function PricingSection() {
  useLocale();
  const { pricesDot, format } = usePlanPricesBrl();
  const [billingPeriod, setBillingPeriod] = useState<BillingToggle>('year');

  const tubequantPlans: {
    planId: PlanName;
    name: string;
    description: string;
    periodLabel: string;
    trial?: string;
    color: string;
    buttonColor: string;
    popular?: boolean;
    features: string[];
    cta: string;
  }[] = [
    {
      planId: 'starter',
      name: t('landing.pricing.starter.name', 'TubeQuant Starter'),
      description: t(
        'landing.pricing.starter.description',
        'Iniciantes: nichos, planos de conteúdo, vídeos em alta'
      ),
      periodLabel: t('landing.pricing.periodMonthShort', '/ mês'),
      trial: t('landing.pricing.starter.trial', '7 dias grátis'),
      color: 'border-border',
      buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
      features: [
        t('landing.pricing.starter.features.0', 'Starter Wizard e nichos recomendados'),
        t('landing.pricing.starter.features.1', 'Planos de conteúdo 7/14/30 dias'),
        t('landing.pricing.starter.features.2', 'Vídeos em alta por país/nicho'),
        t('landing.pricing.starter.features.3', 'Rastreador de canais e explorar nichos'),
        t('landing.pricing.starter.features.4', 'Estimativa básica de ganhos'),
        t('landing.pricing.starter.features.5', 'Até 3 canais'),
      ],
      cta: t('landing.pricing.starter.cta', 'Começar Agora'),
    },
    {
      planId: 'creator',
      name: t('landing.pricing.creator.name', 'TubeQuant Creator'),
      description: t(
        'landing.pricing.creator.description',
        '3 canais: Brasil + gringa — o mais vendido para escalar receita'
      ),
      periodLabel: t('landing.pricing.periodMonthShort', '/ mês'),
      color: 'border-primary',
      buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
      popular: true,
      features: [
        t('landing.pricing.creator.features.0', 'Tudo do Starter'),
        t('landing.pricing.creator.features.1', '3 canais (Brasil + internacional)'),
        t('landing.pricing.creator.features.2', 'Ferramentas Creator e Suno Master Studio'),
        t('landing.pricing.creator.features.3', 'Suporte prioritário'),
        t('landing.pricing.creator.features.4', 'Ideal para validar e triplicar canais'),
        t('landing.pricing.creator.features.5', 'Slot para gringa e monetização em dólar'),
      ],
      cta: t('landing.pricing.creator.cta', 'Começar Agora'),
    },
    {
      planId: 'pro',
      name: t('landing.pricing.pro.name', 'TubeQuant Pro'),
      description: t(
        'landing.pricing.pro.description',
        'Avançado: CPM granular, comparação, projeções'
      ),
      periodLabel: t('landing.pricing.periodMonthShort', '/ mês'),
      color: 'border-border',
      buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
      features: [
        t('landing.pricing.pro.features.0', 'Tudo do Starter'),
        t('landing.pricing.pro.features.1', 'Comparação de canais'),
        t('landing.pricing.pro.features.2', 'Projeções de crescimento'),
        t('landing.pricing.pro.features.3', 'Estimativa avançada (CPM nicho/país)'),
        t('landing.pricing.pro.features.4', 'Hybrid Data Config e API'),
        t('landing.pricing.pro.features.5', 'Até 10 canais'),
      ],
      cta: t('landing.pricing.pro.cta', 'Começar Agora'),
    },
  ];

  const competitorsPlan = {
    name: t('landing.pricing.competitors.name', 'Concorrentes'),
    description: t('landing.pricing.competitors.description', 'Outras ferramentas'),
    price: 'R$ 297-497',
    period: '/mês',
    color: 'border-border',
    buttonColor: 'bg-muted hover:bg-muted/80 text-muted-foreground cursor-not-allowed',
    features: [
      t('landing.pricing.competitors.features.0', 'Funcionalidades básicas'),
      t('landing.pricing.competitors.features.1', 'Sem suporte especializado'),
      t('landing.pricing.competitors.features.2', 'Interface complexa'),
      t('landing.pricing.competitors.features.3', 'Atualizações lentas'),
      t('landing.pricing.competitors.features.4', 'Preço elevado'),
    ],
    cta: t('landing.pricing.competitors.cta', 'Não recomendado'),
  };

  const faqs = [
    {
      question: t('landing.pricing.faq.q1.question', 'Posso cancelar a qualquer momento?'),
      answer: t(
        'landing.pricing.faq.q1.answer',
        'Sim! Você pode cancelar sua assinatura a qualquer momento sem taxas ou penalidades.'
      ),
    },
    {
      question: t(
        'landing.pricing.faq.q2.question',
        'O TubeQuant funciona com canais de qualquer tamanho?'
      ),
      answer: t(
        'landing.pricing.faq.q2.answer',
        'Sim! Nossas ferramentas são eficazes desde canais pequenos até grandes criadores com milhões de inscritos.'
      ),
    },
    {
      question: t('landing.pricing.faq.q3.question', 'Qual a diferença entre Starter e Pro?'),
      answer: t(
        'landing.pricing.faq.q3.answer',
        'O Starter é focado em quem está começando: wizard de nichos, planos de conteúdo (7/14/30 dias), vídeos em alta e rastreador. O Pro inclui tudo isso mais estimativa avançada (CPM por nicho/país), Hybrid Data Config, comparação de canais, projeções de crescimento e API.'
      ),
    },
    {
      question: t('landing.pricing.faq.q4.question', 'Os dados são seguros?'),
      answer: t(
        'landing.pricing.faq.q4.answer',
        'Absolutamente! Usamos criptografia de ponta a ponta e seguimos as melhores práticas de segurança de dados.'
      ),
    },
  ];

  return (
    <section id="pricing" className="bg-surface py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-16 text-center">
          <h2 className="mb-4 text-3xl font-bold text-foreground sm:text-4xl">
            {t('landing.pricing.title', 'Planos que crescem com você')}
          </h2>
          <p className="mx-auto max-w-3xl text-xl text-muted-foreground">
            {t('landing.pricing.subtitle', 'Escolha o plano perfeito para sua jornada no YouTube')}
          </p>
        </div>

        <div className="mb-10 flex flex-col items-center gap-2 sm:items-start">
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

        <div className="mx-auto mb-16 grid max-w-7xl grid-cols-1 items-stretch gap-8 sm:grid-cols-2 xl:grid-cols-4">
          {tubequantPlans.map((plan) => {
            const monthlyDot = pricesDot[plan.planId];
            const annual = formatAnnualFromMonthlyDot(monthlyDot, 10);
            const equivDot =
              annual?.annualDot != null
                ? monthlyEquivalentFromAnnualTotalDot(annual.annualDot)
                : null;

            const showAnnualUi = billingPeriod === 'year' && annual && equivDot;
            const mainPrice = showAnnualUi ? formatPlanPriceBrl(equivDot) : format(plan.planId);
            const periodShown = plan.periodLabel;

            return (
              <div
                key={plan.planId}
                className={cn(
                  'card-neon relative flex flex-col rounded-2xl border-2 bg-card p-8 transition-all duration-300 hover:shadow-(--neon-glow-strong)',
                  plan.color,
                  plan.popular ? 'shadow-(--neon-glow-strong) ring-2 ring-primary/30' : ''
                )}
              >
                {plan.popular ? (
                  <div className="absolute -top-4 left-1/2 -translate-x-1/2 transform">
                    <div className="rounded-full bg-primary px-4 py-1 text-sm font-medium text-primary-foreground">
                      {t('landing.pricing.mostPopular', 'MAIS POPULAR')}
                    </div>
                  </div>
                ) : null}

                <div className="mb-6 shrink-0 text-center">
                  <h3 className="mb-2 text-2xl font-bold text-foreground">{plan.name}</h3>
                  <p className="mb-4 text-muted-foreground">{plan.description}</p>
                  {'trial' in plan && plan.trial ? (
                    <span className="mb-4 block text-sm font-medium text-primary">{plan.trial}</span>
                  ) : null}

                  <Link
                    href="/login"
                    className={cn(
                      'mb-6 block w-full rounded-lg py-3 px-6 text-center font-medium text-primary-foreground transition-colors',
                      plan.buttonColor
                    )}
                  >
                    {plan.cta}
                  </Link>

                  <div className="flex flex-col items-center">

                    {showAnnualUi ? (
                      <>
                        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                          {t('billing.billedYearlyShort', 'Cobrança anual')}
                        </p>
                        <p className="mt-1 text-sm text-muted-foreground line-through decoration-muted-foreground/80">
                          {format(plan.planId)}
                          <span className="font-normal">{plan.periodLabel}</span>
                        </p>
                      </>
                    ) : null}

                    <div className="mt-2 flex items-baseline justify-center">
                      <span className="text-4xl font-bold text-foreground">{mainPrice}</span>
                      <span className="ml-1 text-muted-foreground">{periodShown}</span>
                    </div>

                    {showAnnualUi && annual ? (
                      <p className="mt-2 max-w-[260px] text-center text-xs leading-snug text-muted-foreground">
                        {t(
                          'billing.yearlyOneTimeCharge',
                          'Total no pagamento: {{total}} (cobrança única anual).'
                        ).replace('{{total}}', annual.formatted)}
                      </p>
                    ) : null}
                  </div>
                </div>

                <div className="mb-8 min-h-0 flex-1 space-y-3">
                  {plan.features.map((feature, featureIndex) => (
                    <div key={featureIndex} className="flex items-start">
                      <Check className="mr-3 mt-0.5 h-5 w-5 shrink-0 text-brand" />
                      <span className="text-foreground">{feature}</span>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}

          {/* Concorrentes — preço fixo, sem toggle anual */}
          <div
            className={cn(
              'card-neon relative flex flex-col rounded-2xl border-2 bg-card p-8 transition-all duration-300',
              competitorsPlan.color
            )}
          >
            <div className="mb-8 shrink-0 text-center">
              <h3 className="mb-2 text-2xl font-bold text-foreground">{competitorsPlan.name}</h3>
              <p className="mb-4 text-muted-foreground">{competitorsPlan.description}</p>
              <div
                className={cn(
                  'mb-6 block w-full cursor-not-allowed rounded-lg py-3 px-6 text-center font-medium opacity-80',
                  competitorsPlan.buttonColor
                )}
              >
                {competitorsPlan.cta}
              </div>
              <div className="flex items-baseline justify-center">
                <span className="text-4xl font-bold text-foreground">{competitorsPlan.price}</span>
                <span className="ml-1 text-muted-foreground">{competitorsPlan.period}</span>
              </div>
            </div>
            <div className="mb-8 min-h-0 flex-1 space-y-3">
              {competitorsPlan.features.map((feature, featureIndex) => (
                <div key={featureIndex} className="flex items-start">
                  <Check className="mr-3 mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" />
                  <span className="text-foreground">{feature}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <section
          className="rounded-2xl border border-primary/30 bg-card bg-[radial-gradient(ellipse_at_top,rgba(59,130,246,0.14),transparent_55%)] p-6 shadow-[0_0_48px_-16px_rgba(59,130,246,0.2)] sm:p-8"
          aria-labelledby="landing-enterprise-heading"
        >
          <div className="flex flex-col gap-6">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
              <div className="flex min-w-0 flex-1 items-start gap-3">
                <div className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary/15 text-brand">
                  <Building2 className="size-6" />
                </div>
                <div className="min-w-0 space-y-1">
                  <h2
                    id="landing-enterprise-heading"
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
                <Link href="#contact">{t('billing.enterpriseContactBtn', 'Falar com vendas')}</Link>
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

        <div className="mx-auto mt-16 max-w-3xl">
          <h3 className="mb-12 text-center text-2xl font-bold text-foreground">
            {t('landing.pricing.faq.title', 'Perguntas Frequentes')}
          </h3>
          <div className="space-y-6">
            {faqs.map((faq, index) => (
              <div key={index} className="card-neon rounded-xl border bg-card p-8">
                <h4 className="mb-3 text-lg font-semibold text-foreground">{faq.question}</h4>
                <p className="leading-relaxed text-muted-foreground">{faq.answer}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
