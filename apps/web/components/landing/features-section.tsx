'use client'

import { Link } from '@/components/link'
import { 
  TrendingUp, 
  DollarSign, 
  Users, 
  BarChart3, 
  Target, 
  Zap,
  Shield,
  Globe
} from 'lucide-react'

const features = [
  {
    icon: TrendingUp,
    title: 'Análise em Tempo Real',
    description: 'Monitore o crescimento do seu canal com dados atualizados em tempo real e métricas precisas de engajamento.',
    color: 'text-brand',
    bgColor: 'bg-primary/10'
  },
  {
    icon: DollarSign,
    title: 'Estimativa de Ganhos',
    description: 'Calcule com precisão seus ganhos potenciais baseados em CPM real do seu nicho e país.',
    color: 'text-brand',
    bgColor: 'bg-primary/10'
  },
  {
    icon: Users,
    title: 'Análise de Concorrentes',
    description: 'Compare seu desempenho com concorrentes e descubra oportunidades de crescimento.',
    color: 'text-brand',
    bgColor: 'bg-primary/10'
  },
  {
    icon: BarChart3,
    title: 'Vídeos em Alta',
    description: 'Descubra conteúdo trending no seu nicho e identifique padrões de sucesso.',
    color: 'text-brand',
    bgColor: 'bg-primary/10'
  },
  {
    icon: Target,
    title: 'Projeções Inteligentes',
    description: 'Preveja marcos de crescimento com base em dados históricos e machine learning.',
    color: 'text-brand',
    bgColor: 'bg-primary/10'
  },
  {
    icon: Zap,
    title: 'Insights Acionáveis',
    description: 'Receba recomendações personalizadas para otimizar seu conteúdo e estratégia.',
    color: 'text-brand',
    bgColor: 'bg-primary/10'
  }
]

export function FeaturesSection() {
  return (
    <section className="py-20 bg-surface">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            Tudo que você precisa para
            <span className="text-brand">
              {' '}crescer seu canal
            </span>
          </h2>
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto">
            Ferramentas profissionais desenvolvidas para criadores que levam seu conteúdo a sério
          </p>
        </div>

        {/* Features Grid */}
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
          {features.map((feature, index) => (
            <div
              key={index}
              className="card-neon bg-card rounded-xl p-6 shadow-sm hover:shadow-[var(--neon-glow-strong)] transition-all duration-300 border"
            >
              {/* Icon */}
              <div className={`inline-flex p-3 rounded-lg ${feature.bgColor} mb-4`}>
                <feature.icon className={`w-6 h-6 ${feature.color}`} />
              </div>

              {/* Content */}
              <h3 className="text-lg font-semibold text-foreground mb-2">
                {feature.title}
              </h3>
              <p className="text-muted-foreground leading-relaxed">
                {feature.description}
              </p>
            </div>
          ))}
        </div>

        {/* Bottom CTA - tema dark: fundo primary, botão em contraste fixo */}
        <div className="mt-16 text-center">
          <div className="card-neon bg-primary rounded-2xl p-8 text-primary-foreground border-primary/50 shadow-[var(--neon-glow-strong)] dark:bg-primary dark:text-primary-foreground">
            <h3 className="text-2xl font-bold mb-4">
              Comece a transformar seu canal hoje
            </h3>
            <p className="text-primary-foreground/80 mb-6 max-w-2xl mx-auto">
              Junte-se a milhares de criadores que já estão usando o TubeQuant 
              para potencializar seu crescimento no YouTube
            </p>
            <Link
              href="/cadastro"
              className="inline-block bg-white text-primary px-8 py-3 rounded-lg font-semibold hover:bg-white/90 hover:text-primary transition-colors dark:bg-white dark:text-primary dark:hover:bg-white/90"
            >
              Testar 7 dias grátis
            </Link>
          </div>
        </div>
      </div>
    </section>
  )
}
