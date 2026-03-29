'use client';

import { BarChart3, Target, TrendingUp } from 'lucide-react';
import { Link } from '@/components/link';

export function SolutionSection() {
  return (
    <section className="py-20 bg-surface">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-16">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            Três passos. Uma clareza
            <span className="text-brand"> diferente.</span>
          </h2>
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto">
            Simples de começar. Poderoso no resultado.
          </p>
        </div>

        {/* Steps */}
        <div className="grid md:grid-cols-3 gap-8 mb-16">
          {/* Step 1 */}
          <div className="text-center">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-brand text-white rounded-full text-2xl font-bold mb-6">
              1
            </div>
            <h3 className="text-xl font-semibold text-foreground mb-4">Conecta</h3>
            <p className="text-muted-foreground leading-relaxed mb-4">
              Sem complicação. Conecte seu canal em 30 segundos e receba um diagnóstico completo
              sobre onde você está.
            </p>
            <div className="inline-flex items-center text-sm text-brand">
              <BarChart3 className="w-4 h-4 mr-2" />
              Análise instantânea
            </div>
          </div>

          {/* Step 2 */}
          <div className="text-center">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-brand text-white rounded-full text-2xl font-bold mb-6">
              2
            </div>
            <h3 className="text-xl font-semibold text-foreground mb-4">Define</h3>
            <p className="text-muted-foreground leading-relaxed mb-4">
              Escolha seus objetivos. O TubeQuant calcula exatamente quando você vai chegar baseado
              em dados reais.
            </p>
            <div className="inline-flex items-center text-sm text-brand">
              <Target className="w-4 h-4 mr-2" />
              Metas com data
            </div>
          </div>

          {/* Step 3 */}
          <div className="text-center">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-brand text-white rounded-full text-2xl font-bold mb-6">
              3
            </div>
            <h3 className="text-xl font-semibold text-foreground mb-4">Acompanha</h3>
            <p className="text-muted-foreground leading-relaxed mb-4">
              Mudou algo? O TubeQuant recalcula. Veja o impacto de cada decisão em tempo real.
            </p>
            <div className="inline-flex items-center text-sm text-brand">
              <TrendingUp className="w-4 h-4 mr-2" />
              Projeções live
            </div>
          </div>
        </div>

        {/* Example Quote */}
        <div className="max-w-4xl mx-auto">
          <div className="bg-card rounded-2xl p-8 border shadow-lg">
            <div className="flex items-start mb-4">
              <div className="shrink-0">
                <div className="w-12 h-12 bg-brand/10 rounded-full flex items-center justify-center">
                  <TrendingUp className="w-6 h-6 text-brand" />
                </div>
              </div>
              <div className="ml-4 flex-1">
                <blockquote className="text-lg text-foreground italic leading-relaxed">
                  "Se você continuar assim, vai atingir 100K inscritos em 8 meses. Mudar a
                  frequência de posts para 3x por semana encurta para 5."
                </blockquote>
                <div className="mt-4 text-sm text-muted-foreground">
                  — Exemplo de insight do TubeQuant
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* CTA */}
        <div className="mt-12 text-center">
          <Link
            href="/login"
            className="inline-flex items-center px-8 py-4 bg-brand text-white font-semibold rounded-lg shadow-lg hover:shadow-xl transform hover:-translate-y-1 transition-all duration-200"
          >
            Começar agora →
          </Link>
        </div>
      </div>
    </section>
  );
}
