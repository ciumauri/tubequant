'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Star, Target, Zap, BarChart3, Lightbulb } from 'lucide-react'

const TIPS = [
  {
    icon: Target,
    title: 'Monitore Diariamente',
    text: 'Outliers aparecem rapidamente. Verifique o dashboard todos os dias.',
    iconClass: 'text-brand',
  },
  {
    icon: Zap,
    title: 'Analise Padrões',
    text: 'Procure similaridades entre vídeos que viralizam.',
    iconClass: 'text-yellow-600',
  },
  {
    icon: BarChart3,
    title: 'Compare Períodos',
    text: 'Veja a evolução ao longo do tempo.',
    iconClass: 'text-green-600',
  },
  {
    icon: Lightbulb,
    title: 'Teste Hipóteses',
    text: 'Use aprendizados em novos vídeos.',
    iconClass: 'text-purple-600',
  },
] as const

export function AjudaTips() {
  return (
    <Card className="border-border" data-slot="ajuda-tips">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Star className="size-5 text-foreground" />
          <span className="text-foreground">Dicas Rápidas</span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {TIPS.map(({ icon: Icon, title, text, iconClass }) => (
            <div key={title} className="flex items-start gap-3">
              <Icon className={`mt-1 size-5 ${iconClass}`} />
              <div>
                <h4 className="font-semibold text-foreground">{title}</h4>
                <p className="text-sm text-muted-foreground">{text}</p>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
