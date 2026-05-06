'use client';

import { Link } from '@/components/link';
import { Check, X, Star, TrendingUp } from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';
import { usePlanPricesBrl } from '@/lib/hooks/use-plan-prices-brl';

export function ComparisonSection() {
  useLocale(); // Force re-render when locale changes
  const { format } = usePlanPricesBrl();

  // Obter textos traduzidos para features
  const starterFeatures = [
    t('landing.pricing.starter.features.0', 'Starter Wizard e nichos recomendados'),
    t('landing.pricing.starter.features.1', 'Planos de conteúdo 7/14/30 dias'),
    t('landing.pricing.starter.features.2', 'Vídeos em alta por país/nicho'),
    t('landing.pricing.starter.features.3', 'Rastreador de canais e explorar nichos'),
    t('landing.pricing.starter.features.4', 'Estimativa básica de ganhos'),
    t('landing.pricing.starter.features.5', 'Até 3 canais'),
    t('landing.pricing.pro.features.5', 'Hasta 10 canales'),
    t('landing.pricing.pro.features.1', 'Comparación de canales'),
    t('landing.pricing.pro.features.2', 'Proyecciones de crecimiento'),
    t('landing.pricing.pro.features.3', 'Estimación avanzada (CPM nicho/país)'),
    t('landing.pricing.pro.features.4', 'Hybrid Data Config y API'),
  ];

  /** Matriz Starter / Creator / Pro vs concorrentes; preços via `payment-config`. */
  const plans = [
    {
      name: t('landing.pricing.starter.name', 'TubeQuant\nStarter'),
      description: t(
        'landing.pricing.starter.description',
        '1 Canal: iniciantes, nichos, planos de conteúdo, vídeos em alta'
      ),
      price: `${format('starter')}/mês`,
      priceNote: t('landing.pricing.starter.trial', '7 dias grátis'),
      color: 'border-primary bg-primary/5',
      buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
      features: [
        { name: starterFeatures[0], included: true },
        { name: starterFeatures[1], included: true },
        { name: starterFeatures[2], included: true },
        { name: starterFeatures[3], included: true },
        { name: starterFeatures[4], included: true },
        { name: starterFeatures[5], included: true },
        { name: starterFeatures[6], included: false },
        { name: starterFeatures[7], included: false },
        { name: starterFeatures[8], included: false },
        { name: starterFeatures[9], included: false },
        { name: starterFeatures[10], included: false },
      ],
    },
    {
      name: t('landing.pricing.creator.name', 'TubeQuant\nCreator'),
      description: t(
        'landing.pricing.creator.description',
        '3 canais: Brasil + gringa — escalar receita'
      ),
      price: `${format('creator')}/mês`,
      color: 'border-primary bg-primary/10',
      buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
      popular: true,
      features: [
        { name: starterFeatures[0], included: true },
        { name: starterFeatures[1], included: true },
        { name: starterFeatures[2], included: true },
        { name: starterFeatures[3], included: true },
        { name: starterFeatures[4], included: true },
        { name: starterFeatures[5], included: true },
        { name: starterFeatures[6], included: false },
        { name: starterFeatures[7], included: true },
        { name: starterFeatures[8], included: true },
        { name: starterFeatures[9], included: true },
        { name: starterFeatures[10], included: false },
      ],
    },
    {
      name: t('landing.pricing.pro.name', 'TubeQuant\nPro'),
      description: t(
        'landing.pricing.pro.description',
        'Avançado: CPM granular, comparação, projeções'
      ),
      price: `${format('pro')}/mês`,
      color: 'border-primary bg-primary/10',
      buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
      features: [
        { name: starterFeatures[0], included: true },
        { name: starterFeatures[1], included: true },
        { name: starterFeatures[2], included: true },
        { name: starterFeatures[3], included: true },
        { name: starterFeatures[4], included: true },
        { name: starterFeatures[5], included: true },
        { name: starterFeatures[6], included: true },
        { name: starterFeatures[7], included: true },
        { name: starterFeatures[8], included: true },
        { name: starterFeatures[9], included: true },
        { name: starterFeatures[10], included: true },
      ],
    },
    {
      name: t('landing.pricing.competitors.name', 'Concorrentes'),
      description: t('landing.pricing.competitors.description', 'Outras ferramentas'),
      price: 'R$ 297-497/mês',
      color: 'border-border bg-muted/30',
      buttonColor: 'bg-muted hover:bg-muted/80 text-muted-foreground cursor-not-allowed',
      disabled: true,
      features: [
        { name: starterFeatures[0], included: false },
        { name: starterFeatures[1], included: false },
        { name: starterFeatures[2], included: false },
        { name: starterFeatures[3], included: false },
        { name: starterFeatures[4], included: true },
        { name: starterFeatures[5], included: false },
        { name: starterFeatures[6], included: false },
        { name: starterFeatures[7], included: false },
        { name: starterFeatures[8], included: false },
        { name: starterFeatures[9], included: false },
        { name: starterFeatures[10], included: false },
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
      description: t(
        'landing.comparison.global.description',
        'Cobre canais e vídeos do mundo todo'
      ),
      icon: TrendingUp,
      color: 'text-primary',
    },
  ];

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
          <div className="min-w-[1000px]">
            {/* Plans Header */}
            <div className="grid grid-cols-5 gap-4 mb-6">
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
                  <h3 className="whitespace-pre-line font-bold text-lg">{plan.name}</h3>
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
                className="grid grid-cols-5 gap-4 py-4 border-t border-border"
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
            <div className="grid grid-cols-5 gap-4 mt-6 pt-6 border-t-2 border-border">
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
