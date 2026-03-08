'use client'

import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Loader2, Zap } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { generateMusicKit, type MusicTrack } from '@/lib/api/music'
import { toast } from '@/lib/utils/toast'

const GENRES = [
  'Lofi Hip Hop',
  'Synthwave',
  'Chillwave',
  'Meditative',
  'Funk',
  'Phonk',
  'Trap',
  'EDM',
  'House',
  'Rock',
  'Bossa Nova',
  'Samba',
  'Sertanejo',
] as const

export interface MusicKitResult {
  tracks: MusicTrack[]
  youtube_ready_txt: string
  seo_txt: string
  album_title: string
}

interface MusicStudioMixerProps {
  onKitGenerated: (result: MusicKitResult) => void
}

export function MusicStudioMixer({ onKitGenerated }: MusicStudioMixerProps) {
  useLocale()
  const [genre_base, setGenre_base] = useState('Lofi Hip Hop')
  const [energy, setEnergy] = useState(50)
  const [nostalgia, setNostalgia] = useState(30)
  const [instrumental, setInstrumental] = useState(true)
  const [num_tracks, setNum_tracks] = useState(5)
  const [album_title, setAlbum_title] = useState('Mix 2026')
  const [loading, setLoading] = useState(false)

  const handleGenerate = async () => {
    setLoading(true)
    try {
      const result = await generateMusicKit({
        genre_base,
        energy,
        nostalgia,
        instrumental,
        num_tracks,
        album_title: album_title.trim() || 'Mix 2026',
      })
      onKitGenerated({
        tracks: result.tracks,
        youtube_ready_txt: result.youtube_ready_txt,
        seo_txt: result.seo_txt,
        album_title: album_title.trim() || 'Mix 2026',
      })
      toast.success(t('musicStudio.kitGenerated', 'Kit gerado com sucesso!'))
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Erro ao gerar kit')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Zap className="size-6" />
          {t('musicStudio.title', 'SUNO MASTER STUDIO')}
        </CardTitle>
        <p className="text-sm text-muted-foreground">
          {t('musicStudio.subtitle', 'Estação de produção — batch de faixas + descrição viral (Suno v4)')}
        </p>
      </CardHeader>
      <CardContent className="space-y-6">
        <div>
          <label className="mb-1 block text-sm font-medium text-foreground">
            {t('musicStudio.genreBase', 'Gênero base')}
          </label>
          <select
            value={genre_base}
            onChange={(e) => setGenre_base(e.target.value)}
            className="w-full max-w-xs rounded-lg border border-input bg-background px-3 py-2 text-foreground focus:border-ring focus:outline-none focus:ring-2 focus:ring-ring"
          >
            {GENRES.map((g) => (
              <option key={g} value={g}>{g}</option>
            ))}
          </select>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 flex justify-between text-sm text-foreground">
              <span>{t('musicStudio.energy', 'Energia')}</span>
              <span>{energy}%</span>
            </label>
            <input
              type="range"
              min={0}
              max={100}
              value={energy}
              onChange={(e) => setEnergy(Number(e.target.value))}
              className="w-full accent-primary"
            />
          </div>
          <div>
            <label className="mb-1 flex justify-between text-sm text-foreground">
              <span>{t('musicStudio.nostalgia', 'Nostalgia / Vibe')}</span>
              <span>{nostalgia}%</span>
            </label>
            <input
              type="range"
              min={0}
              max={100}
              value={nostalgia}
              onChange={(e) => setNostalgia(Number(e.target.value))}
              className="w-full accent-primary"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <label className="flex cursor-pointer items-center gap-2 text-sm text-foreground">
            <input
              type="checkbox"
              checked={instrumental}
              onChange={(e) => setInstrumental(e.target.checked)}
              className="rounded border-input accent-primary"
            />
            {t('musicStudio.instrumental', 'Instrumental (sem vocais)')}
          </label>
          <div className="flex items-center gap-2">
            <label className="text-sm text-foreground">{t('musicStudio.numTracks', 'Faixas')}</label>
            <select
              value={num_tracks}
              onChange={(e) => setNum_tracks(Number(e.target.value))}
              className="rounded-lg border border-input bg-background px-2 py-1 text-foreground"
            >
              {[2, 4, 5, 6, 8, 10].map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="mb-1 block text-sm font-medium text-foreground">
            {t('musicStudio.albumTitle', 'Título do álbum')}
          </label>
          <input
            type="text"
            value={album_title}
            onChange={(e) => setAlbum_title(e.target.value)}
            placeholder="Mix 2026"
            maxLength={80}
            className="w-full max-w-md rounded-lg border border-input bg-background px-3 py-2 text-foreground placeholder:text-muted-foreground focus:border-ring focus:outline-none focus:ring-2 focus:ring-ring"
          />
        </div>

        <Button
          onClick={handleGenerate}
          disabled={loading}
        >
          {loading ? (
            <>
              <Loader2 className="mr-2 size-4 animate-spin" />
              {t('musicStudio.generating', 'Gerando…')}
            </>
          ) : (
            t('musicStudio.generateButton', 'GERAR ÁLBUM VIRAL (SUNO v4)')
          )}
        </Button>
      </CardContent>
    </Card>
  )
}
