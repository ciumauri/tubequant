'use client'

import { Badge } from '@/components/ui/badge'
import { HelpCircle, ChevronRight } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { categories } from './data'
import type { FAQItem } from './data'

const CATEGORY_KEYS: Record<string, string> = {
  todos: 'ajuda.catAll',
  básico: 'ajuda.catBasic',
  conceitos: 'ajuda.catConcepts',
  uso: 'ajuda.catHowTo',
  features: 'ajuda.catFeatures',
  estratégias: 'ajuda.catStrategies',
}

interface AjudaFAQProps {
  filteredFAQ: FAQItem[]
  expandedFAQ: number | null
  setExpandedFAQ: (index: number | null) => void
}

export function AjudaFAQ({
  filteredFAQ,
  expandedFAQ,
  setExpandedFAQ,
}: AjudaFAQProps) {
  useLocale()
  return (
    <div data-slot="ajuda-faq">
      <h2 className="mb-4 flex items-center gap-2 font-semibold text-foreground">
        <HelpCircle className="size-5 text-brand" />
        {t('ajuda.faqTitle', 'Perguntas Frequentes')}
      </h2>
      <div className="space-y-4">
        {filteredFAQ.map((item, index) => (
          <div
            key={index}
            className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20"
          >
            <button
              type="button"
              onClick={() => setExpandedFAQ(expandedFAQ === index ? null : index)}
              className="flex w-full items-center justify-between text-left"
            >
              <div className="flex flex-1 items-center gap-3">
                <ChevronRight
                  className={`size-5 text-foreground-subtle transition-transform ${
                    expandedFAQ === index ? 'rotate-90' : ''
                  }`}
                />
                <h3 className="font-semibold text-foreground">
                  {t(item.questionKey, '')}
                </h3>
              </div>
              <Badge
                className={
                  categories.find((c) => c.id === item.category)?.color
                }
              >
                {t(CATEGORY_KEYS[item.category] ?? 'ajuda.catAll', '')}
              </Badge>
            </button>
            {expandedFAQ === index && (
              <div className="mt-4 pl-8 leading-relaxed text-foreground-subtle">
                {t(item.answerKey, '')}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
