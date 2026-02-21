'use client'

import { useState, useMemo } from 'react'
import {
  AjudaHeader,
  AjudaQuickActions,
  AjudaSearch,
  AjudaTutorials,
  AjudaFAQ,
  AjudaChecklistCanal,
  AjudaTips,
  AjudaContact,
  faqData,
} from '@/components/dashboard/ajuda'

export function AjudaPage() {
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('todos')
  const [expandedFAQ, setExpandedFAQ] = useState<number | null>(null)

  const filteredFAQ = useMemo(
    () =>
      faqData.filter((item) => {
        const matchesSearch =
          item.question.toLowerCase().includes(searchTerm.toLowerCase()) ||
          item.answer.toLowerCase().includes(searchTerm.toLowerCase())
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
      <AjudaChecklistCanal />
      <AjudaTips />
      <AjudaContact />
    </div>
  )
}
