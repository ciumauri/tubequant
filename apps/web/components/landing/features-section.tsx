'use client'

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
    color: 'text-blue-600',
    bgColor: 'bg-blue-100'
  },
  {
    icon: DollarSign,
    title: 'Estimativa de Ganhos',
    description: 'Calcule com precisão seus ganhos potenciais baseados em CPM real do seu nicho e país.',
    color: 'text-green-600',
    bgColor: 'bg-green-100'
  },
  {
    icon: Users,
    title: 'Análise de Concorrentes',
    description: 'Compare seu desempenho com concorrentes e descubra oportunidades de crescimento.',
    color: 'text-purple-600',
    bgColor: 'bg-purple-100'
  },
  {
    icon: BarChart3,
    title: 'Vídeos em Alta',
    description: 'Descubra conteúdo trending no seu nicho e identifique padrões de sucesso.',
    color: 'text-orange-600',
    bgColor: 'bg-orange-100'
  },
  {
    icon: Target,
    title: 'Projeções Inteligentes',
    description: 'Preveja marcos de crescimento com base em dados históricos e machine learning.',
    color: 'text-red-600',
    bgColor: 'bg-red-100'
  },
  {
    icon: Zap,
    title: 'Insights Acionáveis',
    description: 'Receba recomendações personalizadas para otimizar seu conteúdo e estratégia.',
    color: 'text-yellow-600',
    bgColor: 'bg-yellow-100'
  }
]

export function FeaturesSection() {
  return (
    <section className="py-20 bg-gray-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
            Tudo que você precisa para
            <span className="text-transparent bg-clip-text bg-linear-to-r from-blue-600 to-purple-600">
              {' '}crescer seu canal
            </span>
          </h2>
          <p className="text-xl text-gray-600 max-w-3xl mx-auto">
            Ferramentas profissionais desenvolvidas para criadores que levam seu conteúdo a sério
          </p>
        </div>

        {/* Features Grid */}
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
          {features.map((feature, index) => (
            <div
              key={index}
              className="bg-white rounded-xl p-6 shadow-sm hover:shadow-lg transition-shadow duration-300 border border-gray-100"
            >
              {/* Icon */}
              <div className={`inline-flex p-3 rounded-lg ${feature.bgColor} mb-4`}>
                <feature.icon className={`w-6 h-6 ${feature.color}`} />
              </div>

              {/* Content */}
              <h3 className="text-lg font-semibold text-gray-900 mb-2">
                {feature.title}
              </h3>
              <p className="text-gray-600 leading-relaxed">
                {feature.description}
              </p>
            </div>
          ))}
        </div>

        {/* Bottom CTA */}
        <div className="mt-16 text-center">
          <div className="bg-linear-to-r from-blue-600 to-purple-600 rounded-2xl p-8 text-white">
            <h3 className="text-2xl font-bold mb-4">
              Comece a transformar seu canal hoje
            </h3>
            <p className="text-blue-100 mb-6 max-w-2xl mx-auto">
              Junte-se a milhares de criadores que já estão usando o TubeQuant 
              para potencializar seu crescimento no YouTube
            </p>
            <button className="bg-white text-blue-600 px-8 py-3 rounded-lg font-semibold hover:bg-gray-50 transition-colors">
              Começar Gratuitamente
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
