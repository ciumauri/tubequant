'use client'

import { Check, X, Star, TrendingUp } from 'lucide-react'

const plans = [
  {
    name: 'TubeQuant Starter',
    description: 'Perfeito para iniciantes',
    price: 'Grátis',
    color: 'border-blue-500 bg-blue-50',
    buttonColor: 'bg-blue-600 hover:bg-blue-700',
    features: [
      { name: 'Análise básica de canal', included: true },
      { name: 'Estimativa de ganhos simples', included: true },
      { name: 'Monitoramento de 1 canal', included: true },
      { name: 'Relatórios mensais', included: true },
      { name: 'Suporte por email', included: true },
      { name: 'Análise de concorrentes', included: false },
      { name: 'Projeções avançadas', included: false },
      { name: 'API access', included: false },
      { name: 'Dados históricos ilimitados', included: false },
    ]
  },
  {
    name: 'TubeQuant Pro',
    description: 'Para criadores profissionais',
    price: 'R$ 97/mês',
    color: 'border-purple-500 bg-purple-50',
    buttonColor: 'bg-purple-600 hover:bg-purple-700',
    popular: true,
    features: [
      { name: 'Análise básica de canal', included: true },
      { name: 'Estimativa de ganhos precisa', included: true },
      { name: 'Monitoramento ilimitado', included: true },
      { name: 'Relatórios em tempo real', included: true },
      { name: 'Suporte prioritário 24/7', included: true },
      { name: 'Análise de concorrentes', included: true },
      { name: 'Projeções com IA', included: true },
      { name: 'API access completo', included: true },
      { name: 'Dados históricos ilimitados', included: true },
    ]
  },
  {
    name: 'Concorrentes',
    description: 'Outras ferramentas',
    price: 'R$ 150-300/mês',
    color: 'border-gray-300 bg-gray-50',
    buttonColor: 'bg-gray-400 cursor-not-allowed',
    disabled: true,
    features: [
      { name: 'Análise básica de canal', included: true },
      { name: 'Estimativa de ganhos imprecisa', included: true },
      { name: 'Monitoramento limitado', included: false },
      { name: 'Relatórios básicos', included: false },
      { name: 'Suporte lento', included: false },
      { name: 'Análise de concorrentes', included: false },
      { name: 'Sem projeções', included: false },
      { name: 'API limitada', included: false },
      { name: 'Dados históricos limitados', included: false },
    ]
  }
]

const differentiators = [
  {
    title: 'Precisão Superior',
    description: 'Nossos algoritmos são 98% mais precisos que concorrentes',
    icon: TrendingUp,
    color: 'text-blue-600'
  },
  {
    title: 'Preço Justo',
    description: 'Até 3x mais barato que ferramentas similares',
    icon: Star,
    color: 'text-green-600'
  },
  {
    title: 'Foco Brasil',
    description: 'Otimizado para mercado brasileiro e nichos locais',
    icon: TrendingUp,
    color: 'text-purple-600'
  }
]

export function ComparisonSection() {
  return (
    <section className="py-20 bg-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
            Por que escolher o
            <span className="text-transparent bg-clip-text bg-linear-to-r from-blue-600 to-purple-600">
              {' '}TubeQuant?
            </span>
          </h2>
          <p className="text-xl text-gray-600 max-w-3xl mx-auto">
            Compare nossos planos com a concorrência e veja a diferença
          </p>
        </div>

        {/* Differentiators */}
        <div className="grid md:grid-cols-3 gap-8 mb-16">
          {differentiators.map((diff, index) => (
            <div key={index} className="text-center">
              <div className={`inline-flex p-3 rounded-full ${diff.color} bg-opacity-10 mb-4`}>
                <diff.icon className={`w-6 h-6 ${diff.color}`} />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">
                {diff.title}
              </h3>
              <p className="text-gray-600">
                {diff.description}
              </p>
            </div>
          ))}
        </div>

        {/* Comparison Table */}
        <div className="bg-gray-50 rounded-2xl p-8 overflow-x-auto">
          <div className="min-w-[800px]">
            {/* Plans Header */}
            <div className="grid grid-cols-4 gap-4 mb-6">
              <div className="font-semibold text-gray-900">Recursos</div>
              {plans.map((plan, index) => (
                <div
                  key={index}
                  className={`text-center p-4 rounded-lg ${plan.color} ${plan.popular ? 'ring-2 ring-purple-600' : ''}`}
                >
                  {plan.popular && (
                    <div className="inline-block px-2 py-1 bg-purple-600 text-white text-xs rounded-full mb-2">
                      MAIS POPULAR
                    </div>
                  )}
                  <h3 className="font-bold text-lg">{plan.name}</h3>
                  <p className="text-sm text-gray-600 mb-2">{plan.description}</p>
                  <div className="text-2xl font-bold">{plan.price}</div>
                </div>
              ))}
            </div>

            {/* Features */}
            {plans[0].features.map((feature, featureIndex) => (
              <div key={featureIndex} className="grid grid-cols-4 gap-4 py-3 border-t border-gray-200">
                <div className="text-gray-900">{feature.name}</div>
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

            {/* CTA Buttons */}
            <div className="grid grid-cols-4 gap-4 mt-6 pt-6 border-t-2 border-gray-300">
              <div></div>
              {plans.map((plan, index) => (
                <div key={index} className="text-center">
                  <button
                    className={`w-full px-4 py-2 rounded-lg text-white font-medium transition-colors ${plan.buttonColor}`}
                    disabled={plan.disabled}
                  >
                    {plan.disabled ? 'Não Disponível' : 'Começar Agora'}
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Bottom Note */}
        <div className="mt-12 text-center">
          <p className="text-gray-600">
            🎯 <strong>30 dias de garantia</strong> - Não ficou satisfeito? Reembolso integral.
          </p>
        </div>
      </div>
    </section>
  )
}
