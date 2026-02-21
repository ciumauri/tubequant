'use client'

import { Video, TrendingUp, DollarSign, Lightbulb } from 'lucide-react'

const ACTIONS = [
  { icon: Video, title: 'Começar Agora', subtitle: 'Tutorial rápido', iconClass: 'text-brand' },
  { icon: TrendingUp, title: 'Encontrar Outliers', subtitle: 'Vídeos virais', iconClass: 'text-success' },
  { icon: DollarSign, title: 'Calcular Ganhos', subtitle: 'Projeções', iconClass: 'text-warning' },
  { icon: Lightbulb, title: 'Dicas Avançadas', subtitle: 'Estratégias', iconClass: 'text-info' },
] as const

export function AjudaQuickActions() {
  return (
    <div
      className="grid grid-cols-1 gap-4 md:grid-cols-4"
      data-slot="ajuda-quick-actions"
    >
      {ACTIONS.map(({ icon: Icon, title, subtitle, iconClass }) => (
        <div
          key={title}
          className="cursor-pointer rounded-xl border border-border bg-surface-raised p-5 text-center transition-all duration-300 hover:shadow-lg hover:border-brand/20"
        >
          <Icon className={`mx-auto mb-2 size-8 ${iconClass}`} />
          <h3 className="text-sm font-semibold text-foreground">{title}</h3>
          <p className="mt-1 text-xs text-foreground-subtle">{subtitle}</p>
        </div>
      ))}
    </div>
  )
}
