'use client';

import { Link } from '@/components/link';
import { Check, X, Star, TrendingUp } from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';

/** Matriz alinhada ao sistema Starter vs Pro. Ver GUIA_USUARIO, TubeQuant_*_Arquitetura_Tecnica. */
const plans = [
  {
    name: 'TubeQuant Starter',
    description: 'Iniciantes: nichos, planos de conteúdo, vídeos em alta',
    price: 'R$ 97/mês',
    priceNote: '7 dias grátis',
    color: 'border-primary bg-primary/5',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    features: [
      { name: 'Starter Wizard e nichos recomendados', included: true },
      { name: 'Planos de conteúdo 7/14/30 dias', included: true },
      { name: 'Vídeos em alta por país/nicho', included: true },
      { name: 'Rastreador de canais e explorar nichos', included: true },
      { name: 'Estimativa básica de ganhos', included: true },
      { name: 'Até 3 canais', included: true },
      { name: 'Até 10 canais', included: false },
      { name: 'Comparação de canais', included: false },
      { name: 'Projeções de crescimento', included: false },
      { name: 'Estimativa avançada (CPM nicho/país)', included: false },
      { name: 'Hybrid Data Config e API', included: false },
    ],
  },
  {
    name: 'TubeQuant Pro',
    description: 'Avançado: CPM granular, comparação, projeções',
    price: 'R$ 147/mês',
    color: 'border-primary bg-primary/5',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    popular: true,
    features: [
      { name: 'Starter Wizard e nichos recomendados', included: true },
      { name: 'Planos de conteúdo 7/14/30 dias', included: true },
      { name: 'Vídeos em alta por país/nicho', included: true },
      { name: 'Rastreador de canais e explorar nichos', included: true },
      { name: 'Estimativa básica de ganhos', included: true },
      { name: 'Até 3 canais', included: true },
      { name: 'Até 10 canais', included: true },
      { name: 'Comparação de canais', included: true },
      { name: 'Projeções de crescimento', included: true },
      { name: 'Estimativa avançada (CPM nicho/país)', included: true },
      { name: 'Hybrid Data Config e API', included: true },
    ],
  },
  {
    name: 'Concorrentes',
    description: 'Outras ferramentas',
    price: 'R$ 197-297/mês',
    color: 'border-border bg-muted',
    buttonColor: 'bg-muted text-muted-foreground cursor-not-allowed',
    disabled: true,
    features: [
      { name: 'Starter Wizard e nichos recomendados', included: false },
      { name: 'Planos de conteúdo 7/14/30 dias', included: false },
      { name: 'Vídeos em alta por país/nicho', included: false },
      { name: 'Rastreador de canais e explorar nichos', included: false },
      { name: 'Estimativa básica de ganhos', included: true },
      { name: 'Até 3 canais', included: false },
      { name: 'Até 10 canais', included: false },
      { name: 'Comparação de canais', included: false },
      { name: 'Projeções de crescimento', included: false },
      { name: 'Estimativa avançada (CPM nicho/país)', included: false },
      { name: 'Hybrid Data Config e API', included: false },
    ],
  },
];

const differentiators = [
  {
    title: t('landing.comparison.precision.title', 'Precisão Superior'),
    description: t(
      'landing.comparison.precision.description',
      'Nossos algoritmos são 98% mais precisos que concorrentes'
    ),
    icon: TrendingUp,
    color: 'text-primary',
  },
  {
    title: t('landing.comparison.price.title', 'Preço Justo'),
    description: t(
      'landing.comparison.price.description',
      'Até 3x mais barato que ferramentas similares'
    ),
    icon: Star,
    color: 'text-primary',
  },
  {
    title: t('landing.comparison.global.title', 'Análise Global'),
    description: t('landing.comparison.global.description', 'Cobre canais e vídeos do mundo todo'),
    icon: TrendingUp,
    color: 'text-primary',
  },
];

export function ComparisonSection() {
  return (
    <section className="py-20 bg-background">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            {t('landing.comparison.title', 'Por que escolher o')}
            <span className="text-brand">
              {' '}
              {t('landing.comparison.titleHighlight', 'TubeQuant?')}
            </span>
          </h2>
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto">
            {t(
              'landing.comparison.subtitle',
              'Compare nossos planos com a concorrência e veja a diferença'
            )}
          </p>
        </div>

        {/* Differentiators */}
        <div className="grid md:grid-cols-3 gap-8 mb-16">
          {differentiators.map((diff, index) => (
            <div key={index} className="card-neon text-center rounded-xl p-6 border">
              <div className={`inline-flex p-3 rounded-full ${diff.color} bg-primary/10 mb-4`}>
                <diff.icon className={`w-6 h-6 ${diff.color}`} />
              </div>
              <h3 className="text-lg font-semibold text-foreground mb-2">{diff.title}</h3>
              <p className="text-muted-foreground">{diff.description}</p>
            </div>
          ))}
        </div>

        {/* Comparison Table */}
        <div className="card-neon bg-surface rounded-2xl p-8 overflow-x-auto border">
          <div className="min-w-[800px]">
            {/* Plans Header */}
            <div className="grid grid-cols-4 gap-4 mb-6">
              <div className="font-semibold text-foreground">
                {t('landing.comparison.features', 'Recursos')}
              </div>
              {plans.map((plan, index) => (
                <div
                  key={index}
                  className={`text-center p-4 rounded-lg ${plan.color} ${plan.popular ? 'ring-2 ring-primary' : ''}`}
                >
                  {plan.popular && (
                    <div className="inline-block px-2 py-1 bg-primary text-primary-foreground text-xs rounded-full mb-2">
                      {t('landing.comparison.mostPopular', 'MAIS POPULAR')}
                    </div>
                  )}
                  <h3 className="font-bold text-lg">{plan.name}</h3>
                  <p className="text-sm text-muted-foreground mb-2">{plan.description}</p>
                  <div className="text-2xl font-bold">{plan.price}</div>
                  {'priceNote' in plan && plan.priceNote && (
                    <div className="text-xs text-primary font-medium mt-1">{plan.priceNote}</div>
                  )}
                </div>
              ))}
            </div>

            {/* Features */}
            {plans[0].features.map((feature, featureIndex) => (
              <div
                key={featureIndex}
                className="grid grid-cols-4 gap-4 py-3 border-t border-border"
              >
                <div className="text-foreground">{feature.name}</div>
                {plans.map((plan, planIndex) => (
                  <div key={planIndex} className="text-center">
                    {plan.features[featureIndex].included ? (
                      <Check className="w-5 h-5 text-green-600 mx-auto" />
                    ) : (
                      <X className="w-5 h-5 text-red-600 mx-auto" />
                    )}
                  </div>
                ))}
              </div>
            ))}

            {/* CTA Buttons - levam ao Starter Wizard (exceto Concorrentes) */}
            <div className="grid grid-cols-4 gap-4 mt-6 pt-6 border-t-2 border-border">
              <div></div>
              {plans.map((plan, index) => (
                <div key={index} className="text-center">
                  {plan.disabled ? (
                    <button
                      className={`w-full px-4 py-2 rounded-lg text-white font-medium transition-colors ${plan.buttonColor}`}
                      disabled
                    >
                      Não Disponível
                    </button>
                  ) : (
                    <Link
                      href="/login"
                      className={`block w-full px-4 py-2 rounded-lg text-white font-medium transition-colors text-center ${plan.buttonColor}`}
                    >
                      Começar Agora
                    </Link>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Bottom Note */}
        <div className="mt-12 text-center">
          <p className="text-muted-foreground">
            {t(
              'landing.comparison.guarantee',
              '🎯 30 dias de garantia - Não ficou satisfeito? Reembolso integral.'
            )}
          </p>
        </div>
      </div>
    </section>
  );
}
