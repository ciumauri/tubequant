'use client';

import { AlertTriangle, Target, Clock, Zap, TrendingDown, Eye } from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';

export function PainPointsSection() {
  useLocale(); // Force re-render when locale changes
  return (
    <section className="py-20 bg-background">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            {t('landing.painPoints.title', 'Você cria. O futuro continua')}
            <span className="text-brand">
              {' '}
              {t('landing.painPoints.titleHighlight', 'incerto.')}
            </span>
          </h2>
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto">
            {t(
              'landing.painPoints.subtitle',
              'Você posta, edita, se dedica. Mas nenhuma ferramenta te diz quando vai chegar onde quer — dado o comportamento de hoje.'
            )}
          </p>
        </div>

        {/* Pain Points Grid */}
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-8 mb-16">
          <div className="text-center">
            <div className="inline-flex p-3 rounded-lg bg-red-500/10 mb-4">
              <TrendingDown className="w-6 h-6 text-red-500" />
            </div>
            <h3 className="text-lg font-semibold text-foreground mb-2">
              {t('landing.painPoints.uselessData.title', 'A palpiteira')}
            </h3>
            <p className="text-muted-foreground text-sm leading-relaxed">
              {t(
                'landing.painPoints.uselessData.description',
                'Saber quantos views teve ontem não muda amanhã. Olhar métricas passadas não constrói futuro.'
              )}
            </p>
          </div>

          <div className="text-center">
            <div className="inline-flex p-3 rounded-lg bg-orange-500/10 mb-4">
              <Clock className="w-6 h-6 text-orange-500" />
            </div>
            <h3 className="text-lg font-semibold text-foreground mb-2">
              {t('landing.painPoints.dreamWithoutDate.title', 'O sonho sem data')}
            </h3>
            <p className="text-muted-foreground text-sm leading-relaxed">
              {t(
                'landing.painPoints.dreamWithoutDate.description',
                'Você tem meta de 100K inscritos. Falta ter data. Nenhuma ferramenta diz quando — dado seu conteúdo atual.'
              )}
            </p>
          </div>

          <div className="text-center">
            <div className="inline-flex p-3 rounded-lg bg-yellow-500/10 mb-4">
              <AlertTriangle className="w-6 h-6 text-yellow-500" />
            </div>
            <h3 className="text-lg font-semibold text-foreground mb-2">
              {t('landing.painPoints.anxiety.title', 'A ansiedade do não-saber')}
            </h3>
            <p className="text-muted-foreground text-sm leading-relaxed">
              {t(
                'landing.painPoints.anxiety.description',
                'Não é falta de dedicação. É falta de visão. Você não sabe se está no caminho certo.'
              )}
            </p>
          </div>

          <div className="text-center">
            <div className="inline-flex p-3 rounded-lg bg-blue-500/10 mb-4">
              <Eye className="w-6 h-6 text-blue-500" />
            </div>
            <h3 className="text-lg font-semibold text-foreground mb-2">
              {t('landing.painPoints.algorithm.title', 'E o algoritmo?')}
            </h3>
            <p className="text-muted-foreground text-sm leading-relaxed">
              {t(
                'landing.painPoints.algorithm.description',
                'Se você não sabe a resposta sobre seu canal, imagina sobre as mudanças do YouTube?'
              )}
            </p>
          </div>
        </div>

        {/* Transition */}
        <div className="text-center">
          <div className="inline-flex items-center px-6 py-3 bg-surface rounded-full text-muted-foreground text-sm font-medium border">
            <span className="w-2 h-2 bg-brand rounded-full mr-2 animate-pulse"></span>
            {t('landing.painPoints.badge', 'Não é mais um app de métricas')}
          </div>
        </div>
      </div>
    </section>
  );
}
