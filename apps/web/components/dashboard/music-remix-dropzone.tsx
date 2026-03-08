'use client'

import { useState, useRef } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Upload, RefreshCw, Music, X } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import {
  uploadAudioForRemix,
  generateRemix,
  REMIX_PRESETS,
  type MusicTrack,
} from '@/lib/api/music'
import { toast } from '@/lib/utils/toast'

export interface MusicRemixDropzoneProps {
  onRemixGenerated?: (tracks: MusicTrack[], title: string) => void
}

export function MusicRemixDropzone({ onRemixGenerated }: MusicRemixDropzoneProps) {
  useLocale()
  const [file, setFile] = useState<File | null>(null)
  const [influence, setInfluence] = useState(65)
  const [selectedPreset, setSelectedPreset] = useState<string | null>(null)
  const [uploadUrl, setUploadUrl] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]
    if (!f) return
    const ext = f.name.toLowerCase().split('.').pop()
    if (!['mp3', 'wav', 'm4a'].includes(ext || '')) {
      toast.error(t('musicStudio.remixInvalidFile', 'Envie um arquivo MP3, WAV ou M4A.'))
      return
    }
    setFile(f)
    setUploadUrl(null)
  }

  const handleRemove = () => {
    setFile(null)
    setUploadUrl(null)
    setSelectedPreset(null)
    if (inputRef.current) inputRef.current.value = ''
  }

  const handleGenerateRemix = async () => {
    if (!file) {
      toast.error(t('musicStudio.remixSelectFile', 'Selecione um áudio primeiro.'))
      return
    }
    if (!selectedPreset) {
      toast.error(t('musicStudio.remixSelectPreset', 'Escolha um preset de transformação.'))
      return
    }
    setLoading(true)
    try {
      let url = uploadUrl
      if (!url) {
        const res = await uploadAudioForRemix(file)
        url = res.upload_url
        setUploadUrl(url)
      }
      const result = await generateRemix({
        upload_url: url,
        remix_preset: selectedPreset,
        influence,
        title: `Remix ${selectedPreset.replace(/_/g, ' ')}`,
        wait: true,
      })
      if (result.tracks && result.tracks.length > 0) {
        onRemixGenerated?.(result.tracks, `Remix ${selectedPreset.replace(/_/g, ' ')}`)
        toast.success(t('musicStudio.remixGenerated', 'Remix gerado com sucesso!'))
      } else {
        toast.success(t('musicStudio.remixTaskCreated', 'Tarefa de remix criada. Consulte o status em Álbuns gerados.'))
      }
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Erro ao gerar remix')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card className="music-card-remix overflow-hidden rounded-xl border-emerald-500/20">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <RefreshCw className="size-5 text-emerald-400" />
          {t('musicStudio.remixStationTitle', 'Estação de Remix')}
        </CardTitle>
        <p className="text-sm text-muted-foreground">
          {t('musicStudio.remixSubtitle', 'Suba um MP3/WAV e transforme em outro ritmo com um clique.')}
        </p>
      </CardHeader>
      <CardContent className="space-y-6">
        {!file ? (
          <div
            role="button"
            tabIndex={0}
            onClick={() => inputRef.current?.click()}
            onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
            className="relative flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-emerald-500/30 bg-muted/20 py-12 transition-all hover:border-emerald-500/50 hover:bg-muted/30 cursor-pointer"
          >
            <div className="audio-visualizer mb-4 opacity-60">
              {[...Array(11)].map((_, i) => (
                <div key={i} className="bar" style={{ animationDelay: `-${(i * 0.1) % 1}s` }} />
              ))}
            </div>
            <Upload className="size-10 text-emerald-400/90 mb-2" />
            <h3 className="text-lg font-semibold text-foreground">
              {t('musicStudio.remixImportTitle', 'Importar áudio de referência')}
            </h3>
            <p className="text-xs text-muted-foreground mt-2 text-center max-w-sm">
              {t('musicStudio.remixImportHint', 'MP3 ou WAV (voz ou melodia) para transformar em um novo ritmo.')}
            </p>
            <input
              ref={inputRef}
              type="file"
              accept=".mp3,.wav,.m4a"
              className="hidden"
              onChange={handleFileChange}
            />
          </div>
        ) : (
          <>
            <div className="flex items-center gap-4 rounded-lg border border-border bg-muted/30 px-3 py-2">
              <Music className="size-5 text-primary" />
              <div className="min-w-0 flex-1">
                <span className="text-sm font-medium text-foreground truncate block">{file.name}</span>
                <span className="text-xs text-muted-foreground">
                  {uploadUrl
                    ? t('musicStudio.remixReady', 'Pronto para remixar')
                    : t('musicStudio.remixWillUpload', 'Será enviado ao gerar')}
                </span>
              </div>
              <Button type="button" variant="ghost" size="sm" onClick={handleRemove} className="text-muted-foreground hover:text-destructive">
                <X className="size-4" />
              </Button>
            </div>

            <div>
              <label className="mb-1 flex justify-between text-sm text-foreground">
                <span>{t('musicStudio.remixInfluence', 'Fidelidade à melodia original')}</span>
                <span>{influence}%</span>
              </label>
              <input
                type="range"
                min={0}
                max={100}
                value={influence}
                onChange={(e) => setInfluence(Number(e.target.value))}
                className="w-full accent-primary"
              />
              <p className="text-xs text-muted-foreground mt-1">
                {influence > 70
                  ? t('musicStudio.remixInfluenceHigh', 'Mantém a voz e notas originais.')
                  : t('musicStudio.remixInfluenceLow', 'Usa mais a vibe e o ritmo.')}
              </p>
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">
                {t('musicStudio.remixPresetLabel', 'Preset de transformação')}
              </label>
              <div className="flex flex-wrap gap-2">
                {REMIX_PRESETS.map((preset) => (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => setSelectedPreset(preset.id)}
                    className={`
                      rounded-lg border px-3 py-2 text-sm transition-colors
                      ${selectedPreset === preset.id
                        ? 'border-emerald-500/50 bg-emerald-500/10 text-foreground'
                        : 'border-border bg-muted/30 text-foreground hover:bg-muted/50'
                      }
                    `}
                  >
                    {t(preset.labelKey, preset.id.replace(/_/g, ' '))}
                  </button>
                ))}
              </div>
            </div>

            <Button
              onClick={handleGenerateRemix}
              disabled={loading || !selectedPreset}
              className="w-full bg-emerald-600 font-semibold text-white hover:bg-emerald-500"
            >
              {loading ? (
                <span className="flex items-center justify-center gap-2">
                  <RefreshCw className="size-4 animate-spin" />
                  {t('musicStudio.remixGenerating', 'Gerando remix…')}
                </span>
              ) : (
                t('musicStudio.remixButton', 'GERAR REMIX PROFISSIONAL')
              )}
            </Button>
          </>
        )}
      </CardContent>
    </Card>
  )
}
