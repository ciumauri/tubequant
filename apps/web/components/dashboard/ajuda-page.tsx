'use client'

import { useState, useMemo } from 'react'
import {
  AjudaHeader,
  AjudaQuickActions,
  AjudaSearch,
  AjudaTutorials,
  AjudaFAQ,
  AjudaTips,
  AjudaContact,
  faqData,
} from '@/components/dashboard/ajuda'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

export function AjudaPage() {
  useLocale()
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('todos')
  const [expandedFAQ, setExpandedFAQ] = useState<number | null>(null)

  const filteredFAQ = useMemo(
    () =>
      faqData.filter((item) => {
        const question = t(item.questionKey, '')
        const answer = t(item.answerKey, '')
        const matchesSearch =
          question.toLowerCase().includes(searchTerm.toLowerCase()) ||
          answer.toLowerCase().includes(searchTerm.toLowerCase())
        const matchesCategory =
          selectedCategory === 'todos' || item.category === selectedCategory
        return matchesSearch && matchesCategory
      }),
    [searchTerm, selectedCategory]
  )

  return (
    <div
      data-slot="ajuda-page"
      className="flex min-w-0 flex-col gap-6"
    >
      <AjudaHeader />
      <AjudaQuickActions />
      <AjudaSearch
        searchTerm={searchTerm}
        setSearchTerm={setSearchTerm}
        selectedCategory={selectedCategory}
        setSelectedCategory={setSelectedCategory}
      />
      <AjudaTutorials />
      <AjudaFAQ
        filteredFAQ={filteredFAQ}
        expandedFAQ={expandedFAQ}
        setExpandedFAQ={setExpandedFAQ}
      />
      <AjudaTips />
      <AjudaContact />
    </div>
  )
}
