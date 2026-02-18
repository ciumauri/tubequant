'use client'

import {
  Search,
  Video,
  Loader2,
  Filter,
  ExternalLink,
  BarChart3,
} from 'lucide-react'
import { useState, useEffect, useMemo } from 'react'
import Link from 'next/link'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { getScrapedNiches, type ScrapedNicheItem } from '@/lib/api/dashboard'
import { toast } from '@/lib/utils/toast'

export function NicheExplorer() {
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<'count' | 'name'>('count')
  const [niches, setNiches] = useState<ScrapedNicheItem[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    getScrapedNiches()
      .then(setNiches)
      .catch((e) => {
        toast.error('Erro ao carregar nichos', {
          description: e instanceof Error ? e.message : 'Os nichos vêm dos vídeos raspados do YouTube. Execute o scraper em Admin → Scrapers.',
        })
        setNiches([])
      })
      .finally(() => setLoading(false))
  }, [])

  const filteredAndSorted = useMemo(() => {
    let list = niches.filter(
      (n) =>
        n.source.toLowerCase().includes(searchQuery.toLowerCase().trim())
    )
    if (sortBy === 'count') {
      list = [...list].sort((a, b) => b.video_count - a.video_count)
    } else {
      list = [...list].sort((a, b) => a.source.localeCompare(b.source))
    }
    return list
  }, [niches, searchQuery, sortBy])

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-foreground md:text-xl">Explorador de Nichos</h2>
          <p className="text-muted-foreground">
            Nichos extraídos do scraper (termos e temas por onde os vídeos foram raspados)
          </p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Filter className="h-5 w-5" />
            Filtros
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="space-y-2">
              <label className="text-sm font-medium">Buscar nicho</label>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Ex: Music, Gaming..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-10"
                />
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Ordenar por</label>
              <Select value={sortBy} onValueChange={(v: 'count' | 'name') => setSortBy(v)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="count">Mais vídeos primeiro</SelectItem>
                  <SelectItem value="name">Nome A–Z</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </CardContent>
      </Card>

      <p className="text-sm text-muted-foreground">
        {filteredAndSorted.length} nicho(s) — dados dos vídeos raspados. Clique em &quot;Ver vídeos&quot; para filtrar na página de Vídeos em alta.
      </p>

      {loading ? (
        <div className="flex justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      ) : filteredAndSorted.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            <BarChart3 className="mx-auto h-12 w-12 mb-4 opacity-50" />
            <p>Nenhum nicho encontrado.</p>
            <p className="text-sm mt-2">
              Os nichos vêm dos vídeos raspados. Um admin pode executar o scraper em Admin → Scrapers para popular esta lista.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredAndSorted.map((item) => (
            <Card key={item.source} className="overflow-hidden">
              <CardContent className="p-0">
                <div className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <h3 className="font-semibold text-foreground truncate" title={item.source}>
                        {item.source}
                      </h3>
                      <p className="text-sm text-muted-foreground mt-1 flex items-center gap-1">
                        <Video className="h-4 w-4" />
                        {item.video_count} vídeo(s) raspado(s)
                      </p>
                    </div>
                    <Link
                      href={`/dashboard/videos?niche=${encodeURIComponent(item.source)}`}
                      className={cn(
                        "shrink-0 inline-flex items-center gap-1 rounded-lg bg-brand px-3 py-2 text-sm font-medium text-white",
                        "hover:bg-brand/90 transition-colors"
                      )}
                    >
                      <ExternalLink className="h-4 w-4" />
                      Ver vídeos
                    </Link>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
