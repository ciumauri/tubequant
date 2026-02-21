'use client'

import { Input } from '@/components/ui/input'
import { Search } from 'lucide-react'
import { categories } from './data'

interface AjudaSearchProps {
  searchTerm: string
  setSearchTerm: (v: string) => void
  selectedCategory: string
  setSelectedCategory: (v: string) => void
}

export function AjudaSearch({
  searchTerm,
  setSearchTerm,
  selectedCategory,
  setSelectedCategory,
}: AjudaSearchProps) {
  return (
    <div
      className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:border-brand/20"
      data-slot="ajuda-search"
    >
      <div className="flex items-center gap-2">
        <Search className="size-5 text-brand" />
        <h3 className="font-semibold text-foreground">Busca Rápida</h3>
      </div>
      <div className="mt-4 space-y-4">
        <Input
          placeholder="Digite sua dúvida ou palavra-chave..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="w-full"
        />
        <div className="flex flex-wrap gap-2">
          {categories.map((category) => (
            <button
              key={category.id}
              type="button"
              onClick={() => setSelectedCategory(category.id)}
              className={`rounded-full px-3 py-1 text-sm font-medium transition-colors ${
                selectedCategory === category.id
                  ? category.color
                  : 'bg-surface text-foreground-subtle hover:bg-accent'
              }`}
            >
              {category.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
