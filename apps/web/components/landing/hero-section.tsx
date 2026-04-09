'use client';

import { useState, useEffect } from 'react';
import { Link } from '@/components/link';
import { ArrowRight, Play, BarChart3, TrendingUp, Users, Eye } from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';

export function HeroSection() {
  const [email, setEmail] = useState('');
  useLocale(); // Force re-render when locale changes

  return (
    <section className="relative bg-linear-to-br from-background via-background to-surface overflow-hidden">
      {/* Background Pattern */}
      <div
        className="absolute inset-0 opacity-50"
        style={{
          backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%239C92AC' fill-opacity='0.05'%3E%3Ccircle cx='30' cy='30' r='2'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
        }}
      ></div>

      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-20 pb-16 sm:pt-24 sm:pb-20">
        <div className="text-center">
          {/* Badge */}
          <div className="inline-flex items-center px-4 py-2 bg-primary/10 text-brand rounded-full text-sm font-medium mb-8 border border-primary/20">
            <TrendingUp className="w-4 h-4 mr-2" />
            {t('landing.hero.badge', '🚀 Ferramenta #1 para Criadores YouTube')}
          </div>

          {/* Main Heading */}
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold text-foreground mb-6">
            <span className="block">{t('landing.hero.title', 'Qual o rumo do seu')}</span>
            <span className="block text-brand">{t('landing.hero.titleHighlight', 'canal?')}</span>
          </h1>

          {/* Subheading */}
          <p className="text-xl text-muted-foreground mb-10 max-w-3xl mx-auto leading-relaxed">
            {t(
              'landing.hero.subtitle',
              'Você pode saber quantos views teve ontem, mas sabe quando vai chegar onde quer? Não viva do passado. O que importa é o futuro do seu canal.'
            )}
          </p>

          {/* CTA Buttons */}
          <div className="flex flex-col sm:flex-row gap-4 justify-center mb-12">
            <Link
              href="#solution"
              className="inline-flex items-center justify-center px-8 py-4 bg-primary text-primary-foreground font-semibold rounded-lg shadow-lg hover:shadow-xl transform hover:-translate-y-1 transition-all duration-200"
            >
              <Play className="w-5 h-5 mr-2" />
              {t('landing.hero.ctaPrimary', 'Ver como funciona')}
            </Link>
            <Link
              href="#pain-points"
              className="inline-flex items-center justify-center px-8 py-4 bg-background text-foreground font-semibold rounded-lg shadow-md hover:shadow-(--neon-glow) border hover:border-(--neon-border) transform hover:-translate-y-1 transition-all duration-200"
            >
              {t('landing.hero.ctaSecondary', 'Entrar na lista →')}
            </Link>
          </div>

          {/* Trust Indicators */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-8 max-w-4xl mx-auto">
            <div className="text-center">
              <div className="text-3xl font-bold text-foreground mb-1">10K+</div>
              <div className="text-sm text-muted-foreground">
                {t('landing.hero.trustChannels', 'Canais Analisados')}
              </div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-foreground mb-1">98%</div>
              <div className="text-sm text-muted-foreground">
                {t('landing.hero.trustAccuracy', 'Precisão')}
              </div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-foreground mb-1">24/7</div>
              <div className="text-sm text-muted-foreground">
                {t('landing.hero.trustMonitoring', 'Monitoramento')}
              </div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-foreground mb-1">4.9⭐</div>
              <div className="text-sm text-muted-foreground">
                {t('landing.hero.trustRating', 'Avaliação')}
              </div>
            </div>
          </div>
        </div>

        {/* Email Capture */}
        <div className="mt-16 max-w-md mx-auto">
          <div className="card-neon bg-card rounded-xl shadow-lg p-6 border">
            <h3 className="text-lg font-semibold text-foreground mb-2">
              {t('landing.hero.emailCaptureTitle', 'Receba Análise Gratuita')}
            </h3>
            <p className="text-sm text-muted-foreground mb-4">
              {t(
                'landing.hero.emailCaptureSubtitle',
                'Digite seu email e receba uma análise completa do seu canal'
              )}
            </p>
            <div className="flex gap-2">
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder={t('landing.hero.emailPlaceholder', 'seu@email.com')}
                className="flex-1 px-4 py-2 bg-background border border-border rounded-lg text-foreground placeholder-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent"
              />
              <button
                type="submit"
                className="px-4 py-2 bg-primary text-primary-foreground font-medium rounded-lg hover:bg-primary/90 transition-colors"
              >
                {t('landing.hero.emailSubmit', 'Enviar')}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Wave */}
      <div className="absolute bottom-0 left-0 right-0">
        <svg
          className="w-full h-16 text-background"
          viewBox="0 0 1440 64"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M0 64L60 58.7C120 53 240 43 360 37.3C480 32 600 32 720 34.7C840 37 960 43 1080 45.3C1200 48 1320 48 1380 48L1440 48V64H1380C1320 64 1200 64 1080 64C960 64 840 64 720 64C600 64 480 64 360 64C240 64 120 64 60 64H0Z"
            fill="currentColor"
          />
        </svg>
      </div>
    </section>
  );
}
