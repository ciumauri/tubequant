'use client'

import { useState, useEffect } from 'react'
import { MusicStudioMixer } from '@/components/dashboard/music-studio-mixer'
import { MusicBatchPlayer } from '@/components/dashboard/music-batch-player'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { getMusicKits, deleteMusicKit, type MusicKitFromApi } from '@/lib/api/music'
import type { MusicKitResult } from '@/components/dashboard/music-studio-mixer'
import { Disc3, Trash2, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { toast } from '@/lib/utils/toast'

export function MusicStudioDashboard() {
  useLocale()
  const [kits, setKits] = useState<MusicKitFromApi[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [loadingKits, setLoadingKits] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoadingKits(true)
    getMusicKits()
      .then((res) => {
        if (!cancelled) {
          setKits(res.kits)
          if (res.kits.length > 0) {
            setSelectedId(res.kits[0].id)
          }
        }
      })
      .catch(() => {
        if (!cancelled) toast.error(t('musicStudio.loadKitsError', 'Erro ao carregar álbuns da sua conta.'))
      })
      .finally(() => {
        if (!cancelled) setLoadingKits(false)
      })
    return () => { cancelled = true }
  }, [])

  const selectedKit = kits.find((k) => k.id === selectedId)

  const handleKitGenerated = (result: MusicKitResult & { id?: string; created_at?: string }) => {
    if (result.id) {
      const newKit: MusicKitFromApi = {
        id: result.id,
        album_title: result.album_title,
        tracks: result.tracks,
        youtube_ready_txt: result.youtube_ready_txt,
        seo_txt: result.seo_txt,
        created_at: result.created_at ?? null,
      }
      setKits((prev) => [newKit, ...prev])
      setSelectedId(result.id)
    }
  }

  const handleRemoveKit = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation()
    try {
      await deleteMusicKit(id)
      setKits((prev) => {
        const next = prev.filter((k) => k.id !== id)
        if (selectedId === id) {
          setSelectedId(next.length > 0 ? next[0].id : null)
        }
        return next
      })
      toast.success(t('musicStudio.albumRemoved', 'Álbum removido da sua conta.'))
    } catch {
      toast.error(t('musicStudio.removeError', 'Erro ao remover álbum.'))
    }
  }

  return (
    <div className="flex flex-col gap-8">
      <MusicStudioMixer onKitGenerated={handleKitGenerated} />

      {loadingKits ? (
        <Card>
          <CardContent className="flex items-center justify-center py-8">
            <Loader2 className="size-8 animate-spin text-muted-foreground" />
          </CardContent>
        </Card>
      ) : kits.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Disc3 className="size-5" />
              {t('musicStudio.albumsGenerated', 'Álbuns gerados')}
            </CardTitle>
            <p className="text-sm text-muted-foreground">
              {t('musicStudio.albumsFromAccount', 'Álbuns salvos na sua conta. Clique para ver as faixas e baixar o kit.')}
            </p>
          </CardHeader>
          <CardContent className="space-y-3">
            <ul className="flex flex-wrap gap-2">
              {kits.map((kit) => (
                <li key={kit.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(kit.id)}
                    className={`
                      flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm transition-colors
                      ${selectedId === kit.id
                        ? 'border-primary bg-primary/10 text-foreground'
                        : 'border-border bg-muted/30 text-foreground hover:bg-muted/50'
                      }
                    `}
                  >
                    <span className="font-medium">{kit.album_title}</span>
                    <span className="text-muted-foreground">
                      ({kit.tracks.length} {t('musicStudio.tracks', 'faixas')})
                    </span>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 shrink-0 text-muted-foreground hover:text-destructive"
                      onClick={(e) => handleRemoveKit(e, kit.id)}
                      aria-label={t('musicStudio.removeAlbum', 'Remover álbum da lista')}
                    >
                      <Trash2 className="size-3.5" />
                    </Button>
                  </button>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      ) : null}

      {selectedKit && (
        <MusicBatchPlayer
          tracks={selectedKit.tracks}
          youtubeReadyTxt={selectedKit.youtube_ready_txt}
          seoTxt={selectedKit.seo_txt}
          albumTitle={selectedKit.album_title}
        />
      )}
    </div>
  )
}
