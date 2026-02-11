'use client'

import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { HelpCircle, ChevronRight } from 'lucide-react'
import { faqData } from './data'
import { categories } from './data'
import type { FAQItem } from './data'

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
  return (
    <div data-slot="ajuda-faq">
      <h2 className="mb-6 flex items-center gap-2 text-2xl font-bold">
        <HelpCircle className="size-6 text-foreground" />
        <span className="text-foreground">Perguntas Frequentes</span>
      </h2>
      <div className="space-y-4">
        {filteredFAQ.map((item, index) => (
          <Card
            key={index}
            className="border-border transition-shadow hover:shadow-md"
          >
            <CardContent className="p-6">
              <button
                type="button"
                onClick={() => setExpandedFAQ(expandedFAQ === index ? null : index)}
                className="flex w-full items-center justify-between text-left"
              >
                <div className="flex flex-1 items-center gap-3">
                  <ChevronRight
                    className={`size-5 text-muted-foreground transition-transform ${
                      expandedFAQ === index ? 'rotate-90' : ''
                    }`}
                  />
                  <h3 className="text-lg font-semibold text-foreground">
                    {item.question}
                  </h3>
                </div>
                <Badge
                  className={
                    categories.find((c) => c.id === item.category)?.color
                  }
                >
                  {categories.find((c) => c.id === item.category)?.label}
                </Badge>
              </button>
              {expandedFAQ === index && (
                <div className="mt-4 pl-8 leading-relaxed text-muted-foreground">
                  {item.answer}
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}
