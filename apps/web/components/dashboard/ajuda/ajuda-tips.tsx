'use client'

import { Star, Target, Zap, BarChart3, Lightbulb } from 'lucide-react'
import { t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'

const TIPS = [
  { icon: Target, titleKey: 'ajuda.tipMonitorTitle', textKey: 'ajuda.tipMonitorText', iconClass: 'text-brand' },
  { icon: Zap, titleKey: 'ajuda.tipAnalyzeTitle', textKey: 'ajuda.tipAnalyzeText', iconClass: 'text-warning' },
  { icon: BarChart3, titleKey: 'ajuda.tipCompareTitle', textKey: 'ajuda.tipCompareText', iconClass: 'text-success' },
  { icon: Lightbulb, titleKey: 'ajuda.tipTestTitle', textKey: 'ajuda.tipTestText', iconClass: 'text-info' },
] as const

export function AjudaTips() {
  useLocale()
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
        {TIPS.map(({ icon: Icon, titleKey, textKey, iconClass }) => (
          <div key={titleKey} className="flex items-start gap-3">
            <Icon className={`mt-1 size-5 shrink-0 ${iconClass}`} />
            <div>
              <h4 className="font-semibold text-foreground">{t(titleKey, '')}</h4>
              <p className="text-sm text-foreground-subtle">{t(textKey, '')}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
