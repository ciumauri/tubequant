'use client'

import { Link } from '@/components/link'
import { Check, Star, Zap, Shield } from 'lucide-react'

/** Recursos alinhados ao sistema: Starter AI (iniciantes) e Pro (monitoramento avançado). Ver GUIA_USUARIO, TubeQuant_*_Arquitetura_Tecnica, SISTEMA_FUNCIONAL. */
const pricingPlans = [
  {
    name: 'Starter',
    description: 'Para quem está começando: nichos, planos de conteúdo e vídeos em alta',
    price: 'R$ 47',
    period: '/mês',
    trial: '7 dias grátis',
    color: 'border-border',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    features: [
      'Starter Wizard: objetivo, tempo e nichos recomendados',
      'Planos de conteúdo 7/14/30 dias (título + roteiro por dia)',
      'Vídeos em alta por país e nicho',
      'Rastreador de canais e explorar nichos',
      'Banco de títulos e descoberta de canais',
      'Ranking por nicho',
      'Estimativa básica de ganhos',
      'Dashboard e insights',
      'Suporte por email e comunidade'
    ],
    cta: 'Testar 7 dias grátis'
  },
  {
    name: 'Pro',
    description: 'Monitoramento avançado: CPM granular, comparação e projeções',
    price: 'R$ 97',
    period: '/mês',
    color: 'border-primary',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    popular: true,
    features: [
      'Tudo do Starter',
      'Estimativa avançada: CPM por nicho e país, bulk e benchmarks',
      'Hybrid Data Config: múltiplas fontes (API + scraping)',
      'Comparação de canais lado a lado',
      'Projeções de crescimento (marcos de inscritos)',
      'Dados históricos e séries temporais',
      'API access e exportação de dados',
      'Suporte prioritário'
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
      'Integração e API dedicada',
      'Success manager e SLA',
      'Treinamento para equipe',
      'White label opcional'
    ],
    cta: 'Assinar Agora'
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
    answer: 'O Starter é focado em quem está começando: wizard de nichos, planos de conteúdo (7/14/30 dias), vídeos em alta e rastreador. O Pro inclui tudo isso mais estimativa avançada (CPM por nicho/país), Hybrid Data Config, comparação de canais, projeções de crescimento e API.'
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

        {/* Pricing Cards - botões alinhados no bottom */}
        <div className="grid md:grid-cols-3 gap-8 mb-16 items-stretch">
          {pricingPlans.map((plan, index) => (
            <div
              key={index}
              className={`card-neon relative flex flex-col bg-card rounded-2xl p-8 border-2 ${plan.color} ${plan.popular ? 'shadow-[var(--neon-glow-strong)] ring-2 ring-primary/30' : ''
                } hover:shadow-[var(--neon-glow-strong)] transition-all duration-300`}
            >
              {plan.popular && (
                <div className="absolute -top-4 left-1/2 transform -translate-x-1/2">
                  <div className="bg-primary text-primary-foreground px-4 py-1 rounded-full text-sm font-medium">
                    MAIS POPULAR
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
                href="/cadastro"
                className={`block w-full py-3 px-6 rounded-lg text-primary-foreground font-medium transition-colors shrink-0 text-center ${plan.buttonColor}`}
              >
                {plan.cta}
              </Link>
            </div>
          ))}
        </div>

        {/* Trust Badges */}
        <div className="card-neon bg-card rounded-2xl p-8 text-center mb-16 border">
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
              <div key={index} className="card-neon bg-card rounded-lg p-6 border">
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
