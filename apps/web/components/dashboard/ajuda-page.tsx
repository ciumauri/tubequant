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
      className="mx-auto w-full max-w-7xl space-y-6 p-4 sm:space-y-8 sm:p-6"
      data-slot="ajuda-page"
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
