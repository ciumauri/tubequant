'use client'

import { Video, TrendingUp, DollarSign, Lightbulb } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const ACTIONS = [
  { icon: Video, titleKey: 'quickStart' as const, subtitleKey: 'quickStartSub' as const, iconClass: 'text-brand' },
  { icon: TrendingUp, titleKey: 'findOutliers' as const, subtitleKey: 'findOutliersSub' as const, iconClass: 'text-success' },
  { icon: DollarSign, titleKey: 'calcEarnings' as const, subtitleKey: 'calcEarningsSub' as const, iconClass: 'text-warning' },
  { icon: Lightbulb, titleKey: 'advancedTips' as const, subtitleKey: 'advancedTipsSub' as const, iconClass: 'text-info' },
] as const

export function AjudaQuickActions() {
  useLocale()
  return (
    <div
      className="grid grid-cols-1 gap-4 md:grid-cols-4"
      data-slot="ajuda-quick-actions"
    >
      {ACTIONS.map(({ icon: Icon, titleKey, subtitleKey, iconClass }) => (
        <div
          key={titleKey}
          className="cursor-pointer rounded-xl border border-border bg-surface-raised p-5 text-center transition-all duration-300 hover:shadow-lg hover:border-brand/20"
        >
          <Icon className={`mx-auto mb-2 size-8 ${iconClass}`} />
          <h3 className="text-sm font-semibold text-foreground">{t(`ajuda.${titleKey}`, titleKey)}</h3>
          <p className="mt-1 text-xs text-foreground-subtle">{t(`ajuda.${subtitleKey}`, subtitleKey)}</p>
        </div>
      ))}
    </div>
  )
}
