'use client';

import { Link } from '@/components/link';
import { Check, Star, Zap, Shield } from 'lucide-react';

/** Recursos alinhados ao sistema: Starter AI (iniciantes) e Pro (monitoramento avançado). Ver GUIA_USUARIO, TubeQuant_*_Arquitetura_Tecnica, SISTEMA_FUNCIONAL. */
const pricingPlans = [
  {
    name: 'TubeQuant Starter',
    description: 'Iniciantes: nichos, planos de conteúdo, vídeos em alta',
    price: 'R$ 97',
    period: '/mês',
    trial: '7 dias grátis',
    color: 'border-border',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    features: [
      'Starter Wizard e nichos recomendados',
      'Planos de conteúdo 7/14/30 dias',
      'Vídeos em alta por país/nicho',
      'Rastreador de canais e explorar nichos',
      'Estimativa básica de ganhos',
      'Até 3 canais',
    ],
    cta: 'Começar Agora',
  },
  {
    name: 'TubeQuant Pro',
    description: 'Avançado: CPM granular, comparação, projeções',
    price: 'R$ 147',
    period: '/mês',
    color: 'border-primary',
    buttonColor: 'bg-primary hover:bg-primary/90 text-primary-foreground',
    popular: true,
    features: [
      'Tudo do Starter',
      'Comparação de canais',
      'Projeções de crescimento',
      'Estimativa avançada (CPM nicho/país)',
      'Hybrid Data Config e API',
      'Até 10 canais',
    ],
    cta: 'Começar Agora',
  },
  {
    name: 'Concorrentes',
    description: 'Outras ferramentas',
    price: 'R$ 197-297',
    period: '/mês',
    color: 'border-border',
    buttonColor: 'bg-muted hover:bg-muted/80 text-muted-foreground cursor-not-allowed',
    features: [
      'Funcionalidades básicas',
      'Sem suporte especializado',
      'Interface complexa',
      'Atualizações lentas',
      'Preço elevado',
    ],
    cta: 'Não recomendado',
  },
];

const faqs = [
  {
    question: 'Posso cancelar a qualquer momento?',
    answer: 'Sim! Você pode cancelar sua assinatura a qualquer momento sem taxas ou penalidades.',
  },
  {
    question: 'O TubeQuant funciona com canais de qualquer tamanho?',
    answer:
      'Sim! Nossas ferramentas são eficazes desde canais pequenos até grandes criadores com milhões de inscritos.',
  },
  {
    question: 'Qual a diferença entre Starter e Pro?',
    answer:
      'O Starter é focado em quem está começando: wizard de nichos, planos de conteúdo (7/14/30 dias), vídeos em alta e rastreador. O Pro inclui tudo isso mais estimativa avançada (CPM por nicho/país), Hybrid Data Config, comparação de canais, projeções de crescimento e API.',
  },
  {
    question: 'Os dados são seguros?',
    answer:
      'Absolutamente! Usamos criptografia de ponta a ponta e seguimos as melhores práticas de segurança de dados.',
  },
];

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
        <div className="grid md:grid-cols-3 gap-8 mb-16 items-stretch max-w-6xl mx-auto">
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
              Precisa de mais? Conheça o Enterprise
            </h3>
            <p className="text-muted-foreground mb-4">
              Para agências, equipes e necessidades personalizadas
            </p>
            <Link
              href="#contact"
              className="inline-flex items-center px-6 py-3 bg-primary text-primary-foreground font-medium rounded-lg hover:bg-primary/90 transition-colors"
            >
              Falar com vendas
            </Link>
          </div>
        </div>

        {/* FAQ */}
        <div className="max-w-3xl mx-auto">
          <h3 className="text-2xl font-bold text-center text-foreground mb-8">
            Perguntas Frequentes
          </h3>
          <div className="space-y-4">
            {faqs.map((faq, index) => (
              <div key={index} className="card-neon bg-card rounded-xl p-6 border">
                <h4 className="text-lg font-semibold text-foreground mb-2">{faq.question}</h4>
                <p className="text-muted-foreground">{faq.answer}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
