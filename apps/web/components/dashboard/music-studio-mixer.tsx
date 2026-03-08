'use client'

import { useState, useEffect, useCallback } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Loader2, Zap, Radio, Check } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { generateMusicKit, generateAudioPrompt, type MusicTrack } from '@/lib/api/music'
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

const LOADING_PHASES = [
  'Sincronizando 808s...',
  'Injetando espacialidade...',
  'Masterizando frequências...',
  'Suno v4 processando...',
  'Preparando mix final...',
]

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
  const [loadingPhase, setLoadingPhase] = useState(LOADING_PHASES[0])
  const [livePrompt, setLivePrompt] = useState<string>('')

  const fetchLivePrompt = useCallback(async () => {
    try {
      const res = await generateAudioPrompt({
        genre_base,
        energy,
        nostalgia,
        instrumental,
      })
      setLivePrompt(res.prompt)
    } catch {
      setLivePrompt('')
    }
  }, [genre_base, energy, nostalgia, instrumental])

  useEffect(() => {
    const t = setTimeout(fetchLivePrompt, 400)
    return () => clearTimeout(t)
  }, [fetchLivePrompt])

  useEffect(() => {
    if (!loading) return
    let i = 0
    const id = setInterval(() => {
      setLoadingPhase(LOADING_PHASES[i % LOADING_PHASES.length])
      i++
    }, 2800)
    return () => clearInterval(id)
  }, [loading])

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
    <Card className="music-card-premium relative overflow-hidden rounded-xl border-border/80">
      <div className="absolute right-3 top-3 flex items-center gap-1.5 rounded border border-emerald-500/40 bg-black/60 px-2 py-1 font-mono text-[10px] uppercase tracking-wider text-emerald-400">
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_6px_#34d399]" />
        SUNO v4 ENGINE / HI-FI ACTIVE
      </div>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-foreground">
          <Zap className="size-6 text-emerald-400" />
          {t('musicStudio.title', 'SUNO MASTER STUDIO')}
        </CardTitle>
        <p className="text-sm text-muted-foreground">
          {t('musicStudio.subtitle', 'Estação de produção — batch de faixas + descrição viral (Suno v4)')}
        </p>
        <div className="flex flex-wrap gap-3 pt-2 text-xs text-muted-foreground">
          <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
            <Check className="size-3.5" /> 44.1kHz
          </span>
          <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
            <Check className="size-3.5" /> Wide Stereo
          </span>
          <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
            <Check className="size-3.5" /> Suno v4 Active
          </span>
        </div>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-6 lg:grid-cols-[1fr,minmax(260px,1fr)]">
          <div className="space-y-6">
            <div>
              <label className="mb-1 block text-sm font-medium text-foreground">
                {t('musicStudio.genreBase', 'Gênero base')}
              </label>
              <select
                value={genre_base}
                onChange={(e) => setGenre_base(e.target.value)}
                className="w-full max-w-xs rounded-lg border border-input bg-background px-3 py-2 text-foreground focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30"
              >
                {GENRES.map((g) => (
                  <option key={g} value={g}>{g}</option>
                ))}
              </select>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 flex items-center justify-between gap-2 text-sm text-foreground">
                  <span className="flex items-center gap-1.5">
                    <Zap className="size-4 text-amber-500" />
                    {t('musicStudio.energy', 'Energia')}
                  </span>
                  <span className={energy > 80 ? 'text-amber-500 font-medium' : ''}>{energy}%</span>
                </label>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={energy}
                  onChange={(e) => setEnergy(Number(e.target.value))}
                  className="slider-energy w-full"
                />
              </div>
              <div>
                <label className="mb-1 flex items-center justify-between gap-2 text-sm text-foreground">
                  <span className="flex items-center gap-1.5">
                    <Radio className="size-4 text-violet-400" />
                    {t('musicStudio.nostalgia', 'Nostalgia / Vibe')}
                  </span>
                  <span>{nostalgia}%</span>
                </label>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={nostalgia}
                  onChange={(e) => setNostalgia(Number(e.target.value))}
                  className="slider-nostalgia w-full"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-4">
              <label className="flex cursor-pointer items-center gap-2 text-sm text-foreground">
                <input
                  type="checkbox"
                  checked={instrumental}
                  onChange={(e) => setInstrumental(e.target.checked)}
                  className="rounded border-input accent-emerald-500"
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
                className="w-full max-w-md rounded-lg border border-input bg-background px-3 py-2 text-foreground placeholder:text-muted-foreground focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30"
              />
            </div>

            {loading && (
              <div className="flex flex-col items-center gap-2 animate-in fade-in duration-300">
                <div className="audio-visualizer">
                  {[...Array(15)].map((_, i) => (
                    <div
                      key={i}
                      className="bar"
                      style={{ animationDelay: `-${(i * 0.07) % 1}s` }}
                    />
                  ))}
                </div>
                <p className="font-mono text-[10px] uppercase tracking-widest text-amber-500 animate-pulse">
                  {loadingPhase}
                </p>
              </div>
            )}

            <Button
              onClick={handleGenerate}
              disabled={loading}
              className="w-full bg-emerald-600 font-semibold text-white hover:bg-emerald-500 focus:ring-emerald-500"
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
          </div>

          <div className="rounded-lg border border-border/80 bg-muted/20 p-3 lg:min-h-[200px]">
            <p className="mb-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Saída técnica (live)
            </p>
            <p className="font-mono text-xs leading-relaxed text-foreground/90 whitespace-pre-wrap break-words">
              {livePrompt || 'Ajuste gênero e sliders para ver o prompt…'}
            </p>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
