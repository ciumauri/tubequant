'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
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
    <Card className="border-border" data-slot="ajuda-search">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Search className="size-5 text-foreground" />
          <span className="text-foreground">Busca Rápida</span>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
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
                  : 'bg-surface text-muted-foreground hover:bg-accent'
              }`}
            >
              {category.label}
            </button>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
