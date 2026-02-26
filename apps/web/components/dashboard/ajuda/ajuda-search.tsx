'use client'

import { Input } from '@/components/ui/input'
import { Search } from 'lucide-react'
import { categories } from './data'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

interface AjudaSearchProps {
  searchTerm: string
  setSearchTerm: (v: string) => void
  selectedCategory: string
  setSelectedCategory: (v: string) => void
}

const CATEGORY_KEYS: Record<string, string> = {
  todos: 'ajuda.catAll',
  básico: 'ajuda.catBasic',
  conceitos: 'ajuda.catConcepts',
  uso: 'ajuda.catHowTo',
  features: 'ajuda.catFeatures',
  estratégias: 'ajuda.catStrategies',
}

export function AjudaSearch({
  searchTerm,
  setSearchTerm,
  selectedCategory,
  setSelectedCategory,
}: AjudaSearchProps) {
  useLocale()
  return (
    <div
      className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:border-brand/20"
      data-slot="ajuda-search"
    >
      <div className="flex items-center gap-2">
        <Search className="size-5 text-brand" />
        <h3 className="font-semibold text-foreground">{t('ajuda.searchTitle', 'Busca Rápida')}</h3>
      </div>
      <div className="mt-4 space-y-4">
        <Input
          placeholder={t('ajuda.searchPlaceholder', 'Digite sua dúvida ou palavra-chave...')}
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
              {t(CATEGORY_KEYS[category.id] ?? 'ajuda.catAll', category.label)}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
