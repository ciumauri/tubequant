'use client';

import { Link } from '@/components/link';
import { Star, Quote } from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';

export function TestimonialsSection() {
  useLocale(); // Force re-render when locale changes

  const stats = [
    { number: '10K+', label: t('landing.testimonials.stats.active', 'Criadores Ativos') },
    { number: '98%', label: t('landing.testimonials.stats.accuracy', 'Precisão') },
    { number: '4.9★', label: t('landing.testimonials.stats.rating', 'Avaliação') },
    { number: '24/7', label: t('landing.testimonials.stats.support', 'Suporte') },
  ];

  const testimonials = [
    {
      name: t('landing.testimonials.t1.name', 'João Silva'),
      role: t('landing.testimonials.t1.role', 'Criador de Conteúdo - Tecnologia'),
      avatar: 'JS',
      content: t(
        'landing.testimonials.t1.content',
        'O TubeQuant transformou completamente minha estratégia. As projeções são tão precisas que consegui planejar melhor meu conteúdo e triplicar meus ganhos em 3 meses.'
      ),
      rating: 5,
      growth: t('landing.testimonials.t1.growth', '+300% ganhos'),
    },
    {
      name: t('landing.testimonials.t2.name', 'Maria Santos'),
      role: t('landing.testimonials.t2.role', 'Canal de Beleza'),
      avatar: 'MS',
      content: t(
        'landing.testimonials.t2.content',
        'A análise de concorrentes me deu insights que nenhuma outra ferramenta oferecia. Finalmente entendi o que fazia meus competidores terem sucesso.'
      ),
      rating: 5,
      growth: t('landing.testimonials.t2.growth', '+150% inscritos'),
    },
    {
      name: t('landing.testimonials.t3.name', 'Pedro Costa'),
      role: t('landing.testimonials.t3.role', 'Educador Financeiro'),
      avatar: 'PC',
      content: t(
        'landing.testimonials.t3.content',
        'Como analista de dados, valorizo muito a precisão. O TubeQuant superou minhas expectativas com algoritmos 98% mais precisos que as alternativas.'
      ),
      rating: 5,
      growth: t('landing.testimonials.t3.growth', '+200% engajamento'),
    },
    {
      name: t('landing.testimonials.t4.name', 'Ana Oliveira'),
      role: t('landing.testimonials.t4.role', 'Canal de Culinaría'),
      avatar: 'AO',
      content: t(
        'landing.testimonials.t4.content',
        'O suporte é incrível e as ferramentas são intuitivas. Comecei com o plano Starter e já migrei para o Pro - vale cada centavo!'
      ),
      rating: 5,
      growth: t('landing.testimonials.t4.growth', '+180% views'),
    },
    {
      name: t('landing.testimonials.t5.name', 'Carlos Mendes'),
      role: t('landing.testimonials.t5.role', 'Gamer e Streamer'),
      avatar: 'CM',
      content: t(
        'landing.testimonials.t5.content',
        'Os vídeos em alta me ajudam a identificar tendências antes de todo mundo. Estou sempre um passo à frente da concorrência.'
      ),
      rating: 5,
      growth: t('landing.testimonials.t5.growth', '+250% crescimento'),
    },
    {
      name: t('landing.testimonials.t6.name', 'Lucia Fernandes'),
      role: t('landing.testimonials.t6.role', 'Canal de Educação'),
      avatar: 'LF',
      content: t(
        'landing.testimonials.t6.content',
        'A estimativa de ganhos é tão precisa que consigo planejar investimentos no meu canal com segurança. Ferramenta indispensável!'
      ),
      rating: 5,
      growth: t('landing.testimonials.t6.growth', '+120% receita'),
    },
  ];

  return (
    <section className="py-20 bg-background">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            {t('landing.testimonials.title', 'Criadores que estão')}
            <span className="text-brand">
              {' '}
              {t('landing.testimonials.titleHighlight', 'transformando seus canais')}
            </span>
          </h2>
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto">
            {t(
              'landing.testimonials.subtitle',
              'Junte-se a milhares de criadores que já alcançaram resultados extraordinários'
            )}
          </p>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-8 mb-16">
          {stats.map((stat, index) => (
            <div key={index} className="text-center">
              <div className="text-3xl sm:text-4xl font-bold text-foreground mb-1">
                {stat.number}
              </div>
              <div className="text-muted-foreground">{stat.label}</div>
            </div>
          ))}
        </div>

        {/* Testimonials Grid */}
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8 mb-16">
          {testimonials.map((testimonial, index) => (
            <div
              key={index}
              className="card-neon bg-card rounded-xl p-6 border hover:shadow-(--neon-glow-strong) transition-all duration-300"
            >
              {/* Quote Icon */}
              <Quote className="w-8 h-8 text-brand mb-4 opacity-20" />

              {/* Content */}
              <p className="text-muted-foreground mb-6 leading-relaxed">"{testimonial.content}"</p>

              {/* Rating */}
              <div className="flex mb-4">
                {[...Array(testimonial.rating)].map((_, i) => (
                  <Star key={i} className="w-4 h-4 text-yellow-500 fill-current" />
                ))}
              </div>

              {/* Author */}
              <div className="flex items-center justify-between">
                <div className="flex items-center">
                  <div className="w-10 h-10 bg-primary rounded-full flex items-center justify-center text-primary-foreground font-semibold text-sm mr-3">
                    {testimonial.avatar}
                  </div>
                  <div>
                    <div className="font-semibold text-foreground">{testimonial.name}</div>
                    <div className="text-sm text-muted-foreground">{testimonial.role}</div>
                  </div>
                </div>
                <div className="text-brand font-semibold text-sm">{testimonial.growth}</div>
              </div>
            </div>
          ))}
        </div>

        {/* Social Proof - tema dark: fundo primary, botões em contraste fixo (não somem no hover) */}
        <div className="card-neon bg-primary rounded-2xl p-8 text-primary-foreground text-center border-primary/50 shadow-(--neon-glow-strong) dark:bg-primary dark:text-primary-foreground">
          <h3 className="text-2xl font-bold mb-4">
            {t('landing.testimonials.ctaTitle', 'Pronto para transformar seu canal?')}
          </h3>
          <p className="text-primary-foreground/80 mb-6 max-w-2xl mx-auto">
            {t(
              'landing.testimonials.ctaSubtitle',
              'Junte-se a milhares de criadores que estão crescendo exponencialmente com dados e insights inteligentes'
            )}
          </p>
          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <Link
              href="/login"
              className="inline-block bg-white text-primary px-8 py-3 rounded-lg font-semibold hover:bg-white/90 hover:text-primary transition-colors dark:bg-white dark:text-primary dark:hover:bg-white/90"
            >
              {t('landing.testimonials.ctaButton', 'Testar 7 dias grátis')}
            </Link>
            <Link
              href="#pricing"
              className="inline-block bg-transparent text-primary-foreground px-8 py-3 rounded-lg font-semibold border border-primary-foreground hover:bg-primary-foreground hover:text-primary transition-colors"
            >
              {t('landing.testimonials.ctaButton2', 'Ver planos')}
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
