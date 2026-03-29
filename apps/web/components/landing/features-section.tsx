'use client';

import {
  BarChart3,
  TrendingUp,
  Target,
  Zap,
  Eye,
  DollarSign,
  Users,
  Shield,
  Globe,
} from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { Link } from '@/components/link';

const features = [
  {
    icon: TrendingUp,
    title: t('landing.features.realtimeAnalysis.title', 'Análise em Tempo Real'),
    description: t(
      'landing.features.realtimeAnalysis.description',
      'Monitore o crescimento do seu canal com dados atualizados em tempo real e métricas precisas de engajamento.'
    ),
    color: 'text-brand',
    bgColor: 'bg-primary/10',
  },
  {
    icon: DollarSign,
    title: t('landing.features.earningsEstimate.title', 'Estimativa de Ganhos'),
    description: t(
      'landing.features.earningsEstimate.description',
      'Calcule com precisão seus ganhos potenciais baseados em CPM real do seu nicho e país.'
    ),
    color: 'text-green-600',
    bgColor: 'bg-green-500/10',
  },
  {
    icon: Target,
    title: t('landing.features.competitorAnalysis.title', 'Análise de Concorrentes'),
    description: t(
      'landing.features.competitorAnalysis.description',
      'Compare seu desempenho com concorrentes e descubra oportunidades de crescimento.'
    ),
    color: 'text-blue-600',
    bgColor: 'bg-blue-500/10',
  },
  {
    icon: Eye,
    title: t('landing.features.trendingVideos.title', 'Vídeos em Alta'),
    description: t(
      'landing.features.trendingVideos.description',
      'Descubra conteúdo trending no seu nicho e identifique padrões de sucesso.'
    ),
    color: 'text-purple-600',
    bgColor: 'bg-purple-500/10',
  },
  {
    icon: BarChart3,
    title: t('landing.features.projections.title', 'Projeções Inteligentes'),
    description: t(
      'landing.features.projections.description',
      'Preveja marcos de crescimento com base em dados históricos e machine learning.'
    ),
    color: 'text-orange-600',
    bgColor: 'bg-orange-500/10',
  },
  {
    icon: Zap,
    title: t('landing.features.insights.title', 'Insights Acionáveis'),
    description: t(
      'landing.features.insights.description',
      'Receba recomendações personalizadas para otimizar seu conteúdo e estratégia.'
    ),
    color: 'text-red-600',
    bgColor: 'bg-red-500/10',
  },
];

export function FeaturesSection() {
  return (
    <section className="py-20 bg-surface">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            {t('landing.features.title', 'Tudo que você precisa para')}
            <span className="text-brand">
              {' '}
              {t('landing.features.titleHighlight', 'crescer seu canal')}
            </span>
          </h2>
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto">
            {t(
              'landing.features.subtitle',
              'Ferramentas profissionais desenvolvidas para criadores que levam seu conteúdo a sério'
            )}
          </p>
        </div>

        {/* Features Grid */}
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
          {features.map((feature, index) => (
            <div
              key={index}
              className="card-neon bg-card rounded-xl p-6 shadow-sm hover:shadow-(--neon-glow-strong) transition-all duration-300 border"
            >
              {/* Icon */}
              <div className={`inline-flex p-3 rounded-lg ${feature.bgColor} mb-4`}>
                <feature.icon className={`w-6 h-6 ${feature.color}`} />
              </div>

              {/* Content */}
              <h3 className="text-lg font-semibold text-foreground mb-2">{feature.title}</h3>
              <p className="text-muted-foreground leading-relaxed">{feature.description}</p>
            </div>
          ))}
        </div>

        {/* Bottom CTA - tema dark: fundo primary, botão em contraste fixo */}
        <div className="mt-16 text-center">
          <div className="card-neon bg-primary rounded-2xl p-8 text-primary-foreground border-primary/50 shadow-(--neon-glow-strong) dark:bg-primary dark:text-primary-foreground">
            <h3 className="text-2xl font-bold mb-4">
              {t('landing.features.ctaTitle', 'Comece a transformar seu canal hoje')}
            </h3>
            <p className="text-primary-foreground/80 mb-6 max-w-2xl mx-auto">
              {t(
                'landing.features.ctaSubtitle',
                'Junte-se a milhares de criadores que já estão usando o TubeQuant para potencializar seu crescimento no YouTube'
              )}
            </p>
            <Link
              href="/login"
              className="inline-block bg-white text-primary px-8 py-3 rounded-lg font-semibold hover:bg-white/90 hover:text-primary transition-colors dark:bg-white dark:text-primary dark:hover:bg-white/90"
            >
              {t('landing.features.ctaButton', 'Testar 7 dias grátis')}
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
