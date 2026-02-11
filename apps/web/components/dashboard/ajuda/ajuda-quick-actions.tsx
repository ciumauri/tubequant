'use client'

import { Card, CardContent } from '@/components/ui/card'
import { Video, TrendingUp, DollarSign, Lightbulb } from 'lucide-react'

const ACTIONS = [
  { icon: Video, title: 'Começar Agora', subtitle: 'Tutorial rápido', iconClass: 'text-brand' },
  { icon: TrendingUp, title: 'Encontrar Outliers', subtitle: 'Vídeos virais', iconClass: 'text-green-600' },
  { icon: DollarSign, title: 'Calcular Ganhos', subtitle: 'Projeções', iconClass: 'text-yellow-600' },
  { icon: Lightbulb, title: 'Dicas Avançadas', subtitle: 'Estratégias', iconClass: 'text-purple-600' },
] as const

export function AjudaQuickActions() {
  return (
    <div
      className="grid grid-cols-1 gap-4 md:grid-cols-4"
      data-slot="ajuda-quick-actions"
    >
      {ACTIONS.map(({ icon: Icon, title, subtitle, iconClass }) => (
        <Card
          key={title}
          className="cursor-pointer border-border transition-shadow hover:shadow-md"
        >
          <CardContent className="p-4 text-center">
            <Icon className={`mx-auto mb-2 size-8 ${iconClass}`} />
            <h3 className="text-sm font-semibold text-foreground">{title}</h3>
            <p className="mt-1 text-xs text-muted-foreground">{subtitle}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
