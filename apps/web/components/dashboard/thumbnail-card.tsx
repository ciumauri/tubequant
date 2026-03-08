'use client'

import { ImageIcon, Wand2, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'

export interface ThumbnailCardProps {
  imageUrl: string | null | undefined
  isGenerating: boolean
  onRegenerate: () => void
  modelLabel?: string
  /** Skeleton quando true (ex.: kit ainda carregando). Cor de fundo #0f172a (slate-950). */
  isLoading?: boolean
  /** Toast de sucesso já é tratado pelo parent; opcional callback pós-download */
  onDownload?: () => void
}

/** Download de data URL ou URL normal como .png */
function downloadImage(url: string, filename = 'thumbnail-tubequant.png') {
  if (url.startsWith('data:')) {
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
  } else {
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    link.click()
  }
}

export function ThumbnailCard({
  imageUrl,
  isGenerating,
  onRegenerate,
  modelLabel = 'Gemini (Nano Banana)',
  isLoading = false,
  onDownload,
}: ThumbnailCardProps) {
  const showSkeleton = isLoading && !imageUrl && !isGenerating
  const showGenerating = isGenerating
  const showImage = !showGenerating && imageUrl
  const showEmpty = !showSkeleton && !showGenerating && !imageUrl

  return (
    <div className="relative w-full max-w-2xl mx-auto overflow-hidden rounded-xl border border-border bg-card shadow-xl">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border bg-muted/30">
        <div className="flex items-center gap-2">
          <ImageIcon className="h-4 w-4 text-brand" />
          <span className="text-sm font-medium text-muted-foreground uppercase tracking-wider">
            Visual Preview
          </span>
        </div>
        {showGenerating && (
          <div className="flex items-center gap-2 text-brand animate-pulse">
            <Wand2 className="h-4 w-4" />
            <span className="text-xs font-bold uppercase">IA Desenhando...</span>
          </div>
        )}
      </div>

      {/* Área da imagem / canvas */}
      <div className="relative aspect-video bg-[#0f172a] flex items-center justify-center group">
        {showSkeleton ? (
          <div className="absolute inset-0 flex items-center justify-center bg-[#0f172a]">
            <div className="h-full w-full animate-pulse rounded-none bg-muted/50" />
          </div>
        ) : showGenerating ? (
          <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-[#0f172a]/90 backdrop-blur-sm">
            <div className="absolute inset-0 overflow-hidden">
              <div className="h-1 w-full bg-gradient-to-r from-transparent via-brand to-transparent absolute left-0 right-0 animate-thumb-scan" />
            </div>
            <RefreshCw className="h-12 w-12 text-brand animate-spin mb-4" />
            <p className="text-sm font-medium text-muted-foreground">
              Aplicando regras &quot;The Game&quot;...
            </p>
          </div>
        ) : showImage ? (
          <>
            <img
              src={imageUrl}
              alt="Thumbnail gerada"
              className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.02]"
            />
            <div className="absolute bottom-3 right-3 rounded bg-black/80 px-1.5 py-0.5 text-[10px] font-bold leading-none text-white">
              10:42
            </div>
          </>
        ) : showEmpty ? (
          <div className="p-8 text-center">
            <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full border border-border bg-muted">
              <ImageIcon className="h-8 w-8 text-muted-foreground" />
            </div>
            <p className="text-sm italic text-muted-foreground">
              O roteiro está pronto. Clique em &quot;Gerar Viral&quot; para criar a Thumbnail.
            </p>
          </div>
        ) : null}
      </div>

      {/* Footer / Ações */}
      <div className="flex items-center justify-between gap-2 p-4 bg-muted/20">
        <div className="flex flex-col min-w-0">
          <span className="text-[10px] font-bold uppercase tracking-tighter text-muted-foreground">
            Motor de geração
          </span>
          <span className="truncate text-xs font-mono text-foreground">{modelLabel}</span>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {showImage && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={() => {
                downloadImage(imageUrl!)
                onDownload?.()
              }}
            >
              <ImageIcon className="h-4 w-4" />
              Baixar PNG
            </Button>
          )}
          <Button
            type="button"
            size="sm"
            className="gap-2 bg-brand text-brand-foreground hover:opacity-90"
            onClick={onRegenerate}
            disabled={isGenerating}
          >
            {isGenerating ? (
              <RefreshCw className="h-4 w-4 animate-spin" />
            ) : (
              <ImageIcon className="h-4 w-4" />
            )}
            {showImage ? 'REGENERAR VIRAL' : 'GERAR VIRAL'}
          </Button>
        </div>
      </div>
    </div>
  )
}
