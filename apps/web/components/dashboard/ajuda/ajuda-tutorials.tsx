'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { BookOpen, ArrowRight, Users, TrendingUp, DollarSign, BarChart3 } from 'lucide-react'

const TUTORIALS = [
  {
    title: 'Primeiros Passos',
    description: 'Aprenda a configurar sua conta e começar a monitorar canais',
    icon: Users,
    steps: ['Faça login', 'Adicione canais', 'Aguarde dados', 'Explore o dashboard'],
    difficulty: 'iniciante',
  },
  {
    title: 'Encontrando Outliers',
    description: 'Descubra como identificar e analisar vídeos que estão viralizando',
    icon: TrendingUp,
    steps: ['Entenda VPH', 'Identifique outliers', 'Analise padrões', 'Aplique aprendizados'],
    difficulty: 'básico',
  },
  {
    title: 'Calculando Ganhos',
    description: 'Use o Earnings Estimator para projetar receitas de canais',
    icon: DollarSign,
    steps: ['Acesse Earnings Estimator', 'Digite ID do canal', 'Configure país/período', 'Veja projeções'],
    difficulty: 'intermediário',
  },
  {
    title: 'Análise Comparativa',
    description: 'Compare canais e descubra quem está crescendo mais rápido',
    icon: BarChart3,
    steps: ['Selecione canais', 'Escolha períodos', 'Analise métricas', 'Identifique tendências'],
    difficulty: 'intermediário',
  },
] as const

function getDifficultyColor(difficulty: string): string {
  switch (difficulty) {
    case 'iniciante':
      return 'bg-green-100 text-green-800'
    case 'básico':
      return 'bg-blue-100 text-blue-800'
    case 'intermediário':
      return 'bg-yellow-100 text-yellow-800'
    default:
      return 'bg-gray-100 text-gray-800'
  }
}

export function AjudaTutorials() {
  return (
    <div data-slot="ajuda-tutorials">
      <h2 className="mb-6 flex items-center gap-2 text-2xl font-bold">
        <BookOpen className="size-6 text-foreground" />
        <span className="text-foreground">Tutoriais Guiados</span>
      </h2>
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        {TUTORIALS.map((tutorial, index) => (
          <Card
            key={index}
            className="border-border transition-shadow hover:shadow-lg"
          >
            <CardHeader>
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div className="rounded-lg border border-border bg-surface p-2">
                    <tutorial.icon className="size-6 text-brand" />
                  </div>
                  <div>
                    <CardTitle className="text-lg text-foreground">
                      {tutorial.title}
                    </CardTitle>
                    <Badge className={getDifficultyColor(tutorial.difficulty)}>
                      {tutorial.difficulty}
                    </Badge>
                  </div>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-muted-foreground">{tutorial.description}</p>
              <div className="space-y-2">
                <h4 className="text-sm font-semibold">Passos:</h4>
                <ol className="space-y-1">
                  {tutorial.steps.map((step, stepIndex) => (
                    <li key={stepIndex} className="flex items-center gap-2 text-sm">
                      <span className="flex size-6 items-center justify-center rounded-full border border-border bg-surface text-xs font-semibold text-brand">
                        {stepIndex + 1}
                      </span>
                      <span className="text-foreground">{step}</span>
                    </li>
                  ))}
                </ol>
              </div>
              <Button className="w-full">
                Começar Tutorial
                <ArrowRight className="ml-2 size-4" />
              </Button>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}
