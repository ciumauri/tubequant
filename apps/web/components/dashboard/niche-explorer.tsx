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
import { useSearchParams } from 'next/navigation'
import { cn } from '@/lib/utils'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { getScrapedNiches, type ScrapedNicheItem } from '@/lib/api/dashboard'
import { toast } from '@/lib/utils/toast'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { VideoSearchLive } from '@/components/dashboard/video-search-live'

export function NicheExplorer() {
  useLocale()
  const searchParams = useSearchParams()
  const launchIdFromUrl = searchParams.get('launch_id') ?? ''
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<'count' | 'name'>('count')
  const [niches, setNiches] = useState<ScrapedNicheItem[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    getScrapedNiches()
      .then(setNiches)
      .catch((e) => {
        toast.error(t('pages.niches.loadError', 'Erro ao carregar nichos'), {
          description: e instanceof Error ? e.message : t('pages.niches.loadErrorHint', 'Os nichos vêm dos vídeos raspados do YouTube. Execute o scraper em Admin → Scrapers.'),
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
    <div
      data-slot="niche-explorer"
      className="flex min-w-0 flex-col gap-6"
    >
      <div
        className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20"
        data-slot="niche-explorer-filters"
      >
        <div className="flex items-center gap-2">
          <Filter className="size-5 text-brand" />
          <h3 className="font-semibold text-foreground">{t('pages.niches.filters', 'Filtros')}</h3>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-4">
          <div className="space-y-2">
            <Label htmlFor="niche-search">{t('pages.niches.searchNiche', 'Buscar nicho')}</Label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-foreground-subtle" />
              <Input
                id="niche-search"
                placeholder={t('pages.niches.searchPlaceholder', 'Ex: Music, Gaming...')}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-10"
              />
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="niche-sort">{t('pages.niches.sortBy', 'Ordenar por')}</Label>
            <Select value={sortBy} onValueChange={(v: 'count' | 'name') => setSortBy(v)}>
              <SelectTrigger id="niche-sort">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="count">{t('pages.niches.sortByCount', 'Mais vídeos primeiro')}</SelectItem>
                <SelectItem value="name">{t('pages.niches.sortByName', 'Nome A–Z')}</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
      </div>

      <p className="text-sm text-foreground-subtle">
        {filteredAndSorted.length} {t('pages.niches.nichesCountHint', 'nicho(s) — dados dos vídeos raspados. Clique em "Ver vídeos" para filtrar na página de Vídeos em alta.')}
      </p>

      {loading ? (
        <div
          className="flex flex-col items-center justify-center rounded-xl border border-border bg-surface-raised py-16"
          data-slot="niche-explorer-loading"
        >
          <Loader2 className="size-8 animate-spin text-brand" />
          <p className="mt-3 text-sm text-foreground-subtle">{t('pages.niches.loadingNiches', 'Carregando nichos...')}</p>
        </div>
      ) : filteredAndSorted.length === 0 ? (
        <div
          className="flex flex-col items-center justify-center rounded-xl border border-border bg-surface-raised py-16 text-center"
          data-slot="niche-explorer-empty"
        >
          <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-primary-glow text-brand">
            <BarChart3 className="size-6" />
          </div>
          <p className="mt-4 font-medium text-foreground">{t('pages.niches.noNicheFound', 'Nenhum nicho encontrado')}</p>
          <p className="mt-1 max-w-sm text-sm text-foreground-subtle">
            {t('pages.niches.noNicheHint', 'Os nichos vêm dos vídeos raspados. Um admin pode executar o scraper em Admin → Scrapers para popular esta lista.')}
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredAndSorted.map((item) => (
            <div
              key={item.source}
              className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20"
              data-slot="niche-card"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <h3
                    className="font-semibold text-foreground truncate"
                    title={item.source}
                  >
                    {item.source}
                  </h3>
                  <p className="mt-1 flex items-center gap-1.5 text-xs text-foreground-subtle">
                    <Video className="size-4 shrink-0 text-foreground-subtle" />
                    {t('pages.videos.scrapedCount', '{{count}} vídeo(s) raspado(s)').replace('{{count}}', String(item.video_count))}
                  </p>
                </div>
                <Link
                  href={`/dashboard/videos?niche=${encodeURIComponent(item.source)}${launchIdFromUrl ? `&launch_id=${encodeURIComponent(launchIdFromUrl)}` : ''}`}
                  className={cn(
                    'inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-brand px-3 py-2 text-sm font-medium text-brand-foreground',
                    'transition-colors hover:bg-brand/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring'
                  )}
                >
                  <ExternalLink className="size-4" />
                  {t('pages.niches.viewVideos', 'Ver vídeos')}
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}

      {launchIdFromUrl && (
        <div className="mt-8 rounded-xl border border-border bg-surface-raised p-5">
          <h3 className="mb-2 text-lg font-semibold text-foreground">
            {t('pages.niches.videoSearchTitle', 'Buscar vídeos por keyword')}
          </h3>
          <p className="mb-4 text-sm text-foreground-subtle">
            {t('pages.niches.videoSearchDescLive', 'Busca em tempo real no YouTube (sem salvar no banco). Pesquise 3+ termos, veja Magic Score e favorite vídeos para validar seu nicho (Dia 1).')}
          </p>
          <VideoSearchLive />
        </div>
      )}
    </div>
  )
}
