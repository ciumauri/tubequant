'use client'

import { useState, useRef } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Play, Pause, Download, Loader2, Music, RefreshCw, Check } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { buildKitZip, type MusicTrack } from '@/lib/api/music'
import { toast } from '@/lib/utils/toast'

function formatDuration(sec?: number): string {
  if (sec == null) return '--:--'
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${String(s).padStart(2, '0')}`
}

interface MusicBatchPlayerProps {
  tracks: MusicTrack[]
  youtubeReadyTxt: string
  seoTxt: string
  albumTitle: string
  onRemixThis?: (track: MusicTrack) => void
}

export function MusicBatchPlayer({ tracks, youtubeReadyTxt, seoTxt, albumTitle, onRemixThis }: MusicBatchPlayerProps) {
  useLocale()
  const [playingIndex, setPlayingIndex] = useState<number | null>(null)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const [downloadingZip, setDownloadingZip] = useState(false)

  const handlePlayPause = (index: number, url?: string) => {
    if (!url) return
    if (playingIndex === index && audioRef.current && !audioRef.current.paused) {
      audioRef.current.pause()
      setPlayingIndex(null)
      return
    }
    if (audioRef.current) {
      audioRef.current.pause()
    }
    const audio = new Audio(url)
    audioRef.current = audio
    audio.play().catch(() => toast.error(t('musicStudio.playError', 'Não foi possível reproduzir')))
    setPlayingIndex(index)
    audio.onended = () => setPlayingIndex(null)
  }

  const handleDownloadZip = async () => {
    setDownloadingZip(true)
    try {
      const blob = await buildKitZip({
        tracks,
        youtube_ready_txt: youtubeReadyTxt,
        seo_txt: seoTxt,
        album_title: albumTitle,
      })
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = `${albumTitle.replace(/\s+/g, '_')}.zip`
      a.click()
      URL.revokeObjectURL(a.href)
      toast.success(t('musicStudio.zipDownloaded', 'Kit baixado!'))
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Erro ao baixar ZIP')
    } finally {
      setDownloadingZip(false)
    }
  }

  if (tracks.length === 0) return null

  return (
    <Card className="result-reveal overflow-hidden rounded-xl border-emerald-500/20 shadow-[0_0_20px_rgba(34,197,94,0.15)]">
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 border-b border-border/50">
        <div className="flex flex-wrap items-center gap-3">
          <CardTitle className="flex items-center gap-2 text-lg">
            <Music className="size-5 text-emerald-400" />
            {t('musicStudio.tracklist', 'Faixas geradas')}
          </CardTitle>
          <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-amber-400">
            <Check className="size-3" />
            MASTERED BY TUBEQUANT / 44.1kHz HI-FI
          </span>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={handleDownloadZip}
          disabled={downloadingZip}
          className="border-emerald-500/30 text-emerald-600 hover:bg-emerald-500/10 dark:text-emerald-400"
        >
          {downloadingZip ? (
            <Loader2 className="mr-2 size-4 animate-spin" />
          ) : (
            <Download className="mr-2 size-4" />
          )}
          {t('musicStudio.downloadKit', 'Baixar Kit completo (.ZIP)')}
        </Button>
      </CardHeader>
      <CardContent className="pt-4">
        <ul className="space-y-2">
          {tracks.map((track, i) => (
            <li
              key={i}
              className="flex flex-wrap items-center gap-3 rounded-lg border border-border/60 bg-muted/20 px-3 py-2 transition-colors hover:bg-muted/30"
            >
              <button
                type="button"
                onClick={() => handlePlayPause(i, track.audio_url)}
                disabled={!track.audio_url}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-500 hover:bg-emerald-500/25 disabled:opacity-50"
                aria-label={playingIndex === i ? t('musicStudio.pause', 'Pausar') : t('musicStudio.play', 'Reproduzir')}
              >
                {playingIndex === i ? <Pause className="size-4" /> : <Play className="size-4" />}
              </button>
              <div className="min-w-0 flex-1">
                <span className="block truncate font-medium text-foreground">
                  {track.title || `Track ${i + 1}`}
                </span>
                <span className="text-xs text-muted-foreground">
                  {formatDuration(track.duration)}
                </span>
              </div>
              <div className="flex items-center gap-2">
                {onRemixThis && track.audio_url && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="text-emerald-500 hover:bg-emerald-500/10 hover:text-emerald-400"
                    onClick={() => onRemixThis(track)}
                  >
                    <RefreshCw className="mr-1 size-3.5" />
                    {t('musicStudio.remixThis', 'Remix This')}
                  </Button>
                )}
                {track.audio_url && (
                  <a
                    href={track.audio_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-emerald-500 hover:underline"
                  >
                    {t('musicStudio.downloadTrack', 'Download')}
                  </a>
                )}
              </div>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  )
}
