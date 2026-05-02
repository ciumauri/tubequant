'use client';

import { Check } from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';
import { Link } from '@/components/link';
import { usePlanPricesBrl } from '@/lib/hooks/use-plan-prices-brl';

export function PricingSection() {
  useLocale(); // Force re-render when locale changes
  const { format } = usePlanPricesBrl();

  /** Preços via API (`payment-config`); planos alinhados ao billing (Starter, Creator, Pro). */
  const pricingPlans = [
    {
      name: t('landing.pricing.starter.name', 'TubeQuant Starter'),
      description: t(
        'landing.pricing.starter.description',
        'Iniciantes: nichos, planos de conteúdo, vídeos em alta'
      ),
      price: format('starter'),
      period: '/mês',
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
      name: t('landing.pricing.creator.name', 'TubeQuant Creator'),
      description: t(
        'landing.pricing.creator.description',
        '3 canais: Brasil + gringa — o mais vendido para escalar receita'
      ),
      price: format('creator'),
      period: '/mês',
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
      name: t('landing.pricing.pro.name', 'TubeQuant Pro'),
      description: t(
        'landing.pricing.pro.description',
        'Avançado: CPM granular, comparação, projeções'
      ),
      price: format('pro'),
      period: '/mês',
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
    {
      name: t('landing.pricing.competitors.name', 'Concorrentes'),
      description: t('landing.pricing.competitors.description', 'Outras ferramentas'),
      price: 'R$ 297-497',
      period: '/mês',
      color: 'border-border',
      buttonColor: 'bg-muted hover:bg-muted/80 text-muted-foreground cursor-not-allowed',
      disabled: true,
      features: [
        t('landing.pricing.competitors.features.0', 'Funcionalidades básicas'),
        t('landing.pricing.competitors.features.1', 'Sem suporte especializado'),
        t('landing.pricing.competitors.features.2', 'Interface complexa'),
        t('landing.pricing.competitors.features.3', 'Atualizações lentas'),
        t('landing.pricing.competitors.features.4', 'Preço elevado'),
      ],
      cta: t('landing.pricing.competitors.cta', 'Não recomendado'),
    },
  ];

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
    <section id="pricing" className="py-20 bg-surface">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            {t('landing.pricing.title', 'Planos que crescem com você')}
          </h2>
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto">
            {t('landing.pricing.subtitle', 'Escolha o plano perfeito para sua jornada no YouTube')}
          </p>
        </div>

        {/* Pricing Cards - botões alinhados no bottom */}
        <div className="grid gap-8 mb-16 items-stretch max-w-7xl mx-auto sm:grid-cols-2 xl:grid-cols-4">
          {pricingPlans.map((plan, index) => (
            <div
              key={index}
              className={`card-neon relative flex flex-col bg-card rounded-2xl p-8 border-2 ${plan.color} ${
                plan.popular ? 'shadow-(--neon-glow-strong) ring-2 ring-primary/30' : ''
              } hover:shadow-(--neon-glow-strong) transition-all duration-300`}
            >
              {plan.popular && (
                <div className="absolute -top-4 left-1/2 transform -translate-x-1/2">
                  <div className="bg-primary text-primary-foreground px-4 py-1 rounded-full text-sm font-medium">
                    {t('landing.pricing.mostPopular', 'MAIS POPULAR')}
                  </div>
                </div>
              )}

              {/* Plan Header */}
              <div className="text-center mb-8 shrink-0">
                <h3 className="text-2xl font-bold text-foreground mb-2">{plan.name}</h3>
                <p className="text-muted-foreground mb-4">{plan.description}</p>
                <div className="flex flex-col items-center">
                  {'trial' in plan && plan.trial && (
                    <span className="text-sm font-medium text-primary mb-1">{plan.trial}</span>
                  )}
                  <div className="flex items-baseline justify-center">
                    <span className="text-4xl font-bold text-foreground">{plan.price}</span>
                    <span className="text-muted-foreground ml-1">{plan.period}</span>
                  </div>
                </div>
              </div>

              {/* Features - ocupa o espaço restante */}
              <div className="space-y-3 mb-8 flex-1 min-h-0">
                {plan.features.map((feature, featureIndex) => (
                  <div key={featureIndex} className="flex items-start">
                    <Check className="w-5 h-5 text-brand mr-3 mt-0.5 shrink-0" />
                    <span className="text-foreground">{feature}</span>
                  </div>
                ))}
              </div>

              {/* CTA Button - leva ao cadastro; novo usuário é Starter com 7 dias grátis */}
              <Link
                href="/login"
                className={`block w-full py-3 px-6 rounded-lg text-primary-foreground font-medium transition-colors shrink-0 text-center ${plan.buttonColor}`}
              >
                {plan.cta}
              </Link>
            </div>
          ))}
        </div>

        {/* Enterprise CTA */}
        <div className="text-center">
          <div className="card-neon bg-card rounded-2xl p-8 border">
            <h3 className="text-xl font-semibold text-foreground mb-2">
              {t('landing.pricing.enterpriseTitle', 'Precisa de mais? Conheça o Enterprise')}
            </h3>
            <p className="text-muted-foreground mb-4">
              {t(
                'landing.pricing.enterpriseSubtitle',
                'Para agências, equipes e necessidades personalizadas'
              )}
            </p>
            <Link
              href="#contact"
              className="inline-flex items-center px-6 py-3 bg-primary text-primary-foreground font-medium rounded-lg hover:bg-primary/90 transition-colors"
            >
              {t('landing.pricing.enterpriseCta', 'Falar com vendas')}
            </Link>
          </div>
        </div>

        {/* FAQ */}
        <div className="max-w-3xl mx-auto mt-16">
          <h3 className="text-2xl font-bold text-center text-foreground mb-12">
            {t('landing.pricing.faq.title', 'Perguntas Frequentes')}
          </h3>
          <div className="space-y-6">
            {faqs.map((faq, index) => (
              <div key={index} className="card-neon bg-card rounded-xl p-8 border">
                <h4 className="text-lg font-semibold text-foreground mb-3">{faq.question}</h4>
                <p className="text-muted-foreground leading-relaxed">{faq.answer}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
