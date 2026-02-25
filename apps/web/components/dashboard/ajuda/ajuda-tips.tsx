'use client'

import { Star, Target, Zap, BarChart3, Lightbulb } from 'lucide-react'
import { t } from '@/lib/i18n/translate'

const TIPS = [
  { icon: Target, title: 'Monitore Diariamente', text: 'Outliers aparecem rapidamente. Verifique o dashboard todos os dias.', iconClass: 'text-brand' },
  { icon: Zap, title: 'Analise Padrões', text: 'Procure similaridades entre vídeos que viralizam.', iconClass: 'text-warning' },
  { icon: BarChart3, title: 'Compare Períodos', text: 'Veja a evolução ao longo do tempo.', iconClass: 'text-success' },
  { icon: Lightbulb, title: 'Teste Hipóteses', text: 'Use aprendizados em novos vídeos.', iconClass: 'text-info' },
] as const

export function AjudaTips() {
  return (
    <div
      className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:border-brand/20"
      data-slot="ajuda-tips"
    >
      <div className="flex items-center gap-2">
        <Star className="size-5 text-brand" />
        <h3 className="font-semibold text-foreground">{t('ajuda.quickTips', 'Dicas Rápidas')}</h3>
      </div>
      <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
        {TIPS.map(({ icon: Icon, title, text, iconClass }) => (
          <div key={title} className="flex items-start gap-3">
            <Icon className={`mt-1 size-5 shrink-0 ${iconClass}`} />
            <div>
              <h4 className="font-semibold text-foreground">{title}</h4>
              <p className="text-sm text-foreground-subtle">{text}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
