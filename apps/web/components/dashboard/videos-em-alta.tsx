'use client'

import { useState, useEffect, useMemo } from 'react'
import { ExternalLink, Loader2, Flame } from 'lucide-react'
import { getScrapedVideos, type ScrapedVideoItem } from '@/lib/api/dashboard'

const YOUTUBE_WATCH = 'https://www.youtube.com/watch?v='

function VideoCard({ v }: { v: ScrapedVideoItem }) {
  const title = (v.title || 'Sem título').slice(0, 70)
  const channel = (v.channel_title || '—').slice(0, 40)
  const views = v.view_count_text || '—'
  const source = (v.source || '').trim() || 'trending'

  return (
    <a
      href={`${YOUTUBE_WATCH}${v.video_id}`}
      target="_blank"
      rel="noopener noreferrer"
      className="group flex flex-col rounded-xl border border-border bg-surface-raised p-4 transition-colors hover:border-brand/40 hover:bg-surface-raised/80"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium text-foreground group-hover:text-brand" title={v.title || undefined}>
            {title}{title.length >= 70 ? '…' : ''}
          </p>
          <p className="mt-0.5 truncate text-xs text-foreground-subtle">{channel}</p>
          <p className="mt-1 text-xs text-foreground-subtle">{views}</p>
        </div>
        <span className="shrink-0 rounded bg-muted px-2 py-0.5 text-xs text-muted-foreground">{source}</span>
      </div>
      <div className="mt-2 flex items-center gap-1 text-xs text-muted-foreground">
        <ExternalLink className="size-3" />
        Ver no YouTube
      </div>
    </a>
  )
}

export function VideosEmAlta() {
  const [videos, setVideos] = useState<ScrapedVideoItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getScrapedVideos(80)
      .then(setVideos)
      .catch((e) => setError(e instanceof Error ? e.message : 'Erro'))
      .finally(() => setLoading(false))
  }, [])

  const uniqueVideos = useMemo(() => {
    const seen = new Set<string>()
    return videos.filter((v) => {
      if (seen.has(v.video_id)) return false
      seen.add(v.video_id)
      return true
    })
  }, [videos])

  if (loading) {
    return (
      <section className="rounded-xl border border-border bg-surface-raised p-6">
        <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-foreground">
          <Flame className="size-5 text-amber-500" />
          Vídeos em alta (por nicho)
        </h2>
        <div className="flex items-center justify-center gap-2 py-12">
          <Loader2 className="size-6 animate-spin text-muted-foreground" />
          <span className="text-sm text-muted-foreground">Carregando vídeos...</span>
        </div>
      </section>
    )
  }

  if (error) {
    return (
      <section className="rounded-xl border border-border bg-surface-raised p-6">
        <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-foreground">
          <Flame className="size-5 text-amber-500" />
          Vídeos em alta
        </h2>
        <p className="text-sm text-destructive">{error}</p>
      </section>
    )
  }

  if (uniqueVideos.length === 0) {
    return (
      <section className="rounded-xl border border-border bg-surface-raised p-6">
        <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-foreground">
          <Flame className="size-5 text-amber-500" />
          Vídeos em alta
        </h2>
        <p className="text-sm text-muted-foreground">
          Nenhum vídeo raspado ainda. Um admin pode executar o scraper em Admin → Scrapers para popular esta seção.
        </p>
      </section>
    )
  }

  return (
    <section className="rounded-xl border border-border bg-surface-raised p-6">
      <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-foreground">
        <Flame className="size-5 text-amber-500" />
        Vídeos em alta — sucessos por nicho
      </h2>
      <p className="mb-4 text-sm text-muted-foreground">
        Vídeos em destaque raspados do YouTube por nicho. Clique para assistir.
      </p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {uniqueVideos.map((v) => (
          <VideoCard key={v.video_id} v={v} />
        ))}
      </div>
    </section>
  )
}
