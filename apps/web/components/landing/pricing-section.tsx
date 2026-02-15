'use client'

import { Check, Star, Zap, Shield } from 'lucide-react'

const pricingPlans = [
  {
    name: 'Starter',
    description: 'Perfeito para quem está começando',
    price: 'R$ 0',
    period: '/mês',
    color: 'border-border',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    features: [
      'Análise de 1 canal',
      'Estimativa básica de ganhos',
      'Relatórios mensais',
      'Suporte por email',
      'Comunidade no Discord',
      'Tutoriais em vídeo'
    ],
    cta: 'Começar Gratuitamente'
  },
  {
    name: 'Pro',
    description: 'Para criadores sérios',
    price: 'R$ 97',
    period: '/mês',
    color: 'border-primary',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    popular: true,
    features: [
      'Análise de canais ilimitados',
      'Estimativa precisa de ganhos',
      'Relatórios em tempo real',
      'Suporte prioritário 24/7',
      'Análise de concorrentes',
      'Projeções com IA',
      'API access',
      'Dados históricos completos',
      'Exportação de dados',
      'Consultorias mensais'
    ],
    cta: 'Assinar Agora'
  },
  {
    name: 'Enterprise',
    description: 'Para agências e equipes',
    price: 'R$ 297',
    period: '/mês',
    color: 'border-primary',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    features: [
      'Tudo do plano Pro',
      'Multi-usuários',
      'Dashboard personalizado',
      'Integração personalizada',
      'Dedicado success manager',
      'SLA garantido',
      'Treinamento para equipe',
      'API ilimitada',
      'White label opcional'
    ],
    cta: 'Falar com Vendas'
  }
]

const faqs = [
  {
    question: 'Posso cancelar a qualquer momento?',
    answer: 'Sim! Você pode cancelar sua assinatura a qualquer momento sem taxas ou penalidades.'
  },
  {
    question: 'O TubeQuant funciona com canais de qualquer tamanho?',
    answer: 'Sim! Nossas ferramentas são eficazes desde canais pequenos até grandes criadores com milhões de inscritos.'
  },
  {
    question: 'Qual a diferença entre Starter e Pro?',
    answer: 'O plano Starter é ideal para começar com análise básica. O plano Pro oferece recursos avançados como projeções com IA, análise de concorrentes e suporte prioritário.'
  },
  {
    question: 'Os dados são seguros?',
    answer: 'Absolutamente! Usamos criptografia de ponta a ponta e seguimos as melhores práticas de segurança de dados.'
  }
]

export function PricingSection() {
  return (
    <section id="pricing" className="py-20 bg-surface">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            Planos que crescem com você
          </h2>
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto">
            Escolha o plano perfeito para sua jornada no YouTube
          </p>
        </div>

        {/* Pricing Cards */}
        <div className="grid md:grid-cols-3 gap-8 mb-16">
          {pricingPlans.map((plan, index) => (
            <div
              key={index}
              className={`relative bg-card rounded-2xl p-8 border-2 ${plan.color} ${
                plan.popular ? 'shadow-xl' : 'shadow-lg'
              } hover:shadow-2xl transition-shadow duration-300`}
            >
              {plan.popular && (
                <div className="absolute -top-4 left-1/2 transform -translate-x-1/2">
                  <div className="bg-primary text-primary-foreground px-4 py-1 rounded-full text-sm font-medium">
                    MAIS POPULAR
                  </div>
                </div>
              )}

              {/* Plan Header */}
              <div className="text-center mb-8">
                <h3 className="text-2xl font-bold text-foreground mb-2">{plan.name}</h3>
                <p className="text-muted-foreground mb-4">{plan.description}</p>
                <div className="flex items-baseline justify-center">
                  <span className="text-4xl font-bold text-foreground">{plan.price}</span>
                  <span className="text-muted-foreground ml-1">{plan.period}</span>
                </div>
              </div>

              {/* Features */}
              <div className="space-y-3 mb-8">
                {plan.features.map((feature, featureIndex) => (
                  <div key={featureIndex} className="flex items-start">
                    <Check className="w-5 h-5 text-green-600 mr-3 mt-0.5 shrink-0" />
                    <span className="text-foreground">{feature}</span>
                  </div>
                ))}
              </div>

              {/* CTA Button */}
              <button
                className={`w-full py-3 px-6 rounded-lg text-primary-foreground font-medium transition-colors ${plan.buttonColor}`}
              >
                {plan.cta}
              </button>
            </div>
          ))}
        </div>

        {/* Trust Badges */}
        <div className="bg-card rounded-2xl p-8 text-center mb-16">
          <div className="flex flex-wrap justify-center items-center gap-8">
            <div className="flex items-center text-muted-foreground">
              <Shield className="w-5 h-5 mr-2 text-green-600" />
              <span>30 dias de garantia</span>
            </div>
            <div className="flex items-center text-muted-foreground">
              <Zap className="w-5 h-5 mr-2 text-yellow-600" />
              <span>Cancelamento a qualquer momento</span>
            </div>
            <div className="flex items-center text-muted-foreground">
              <Star className="w-5 h-5 mr-2 text-blue-600" />
              <span>4.9/5 de avaliação</span>
            </div>
          </div>
        </div>

        {/* FAQ */}
        <div className="max-w-3xl mx-auto">
          <h3 className="text-2xl font-bold text-center text-foreground mb-8">
            Perguntas Frequentes
          </h3>
          <div className="space-y-4">
            {faqs.map((faq, index) => (
              <div key={index} className="bg-card rounded-lg p-6 border border-border">
                <h4 className="font-semibold text-foreground mb-2">{faq.question}</h4>
                <p className="text-muted-foreground">{faq.answer}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
