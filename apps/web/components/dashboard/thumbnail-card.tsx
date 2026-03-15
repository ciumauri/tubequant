'use client'

import { useState, useEffect } from 'react'
import { ImageIcon, Wand2, RefreshCw, Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { getStoredToken } from '@/lib/api/auth'
import { getApiBaseUrl } from '@/lib/api/config'

export interface ThumbnailCardProps {
  imageUrl: string | null | undefined
  /** Path para download quando a imagem foi salva no storage (ex: /api/llm/generated-image/xxx). Requer auth. */
  downloadUrl?: string | null
  isGenerating: boolean
  onRegenerate: () => void
  modelLabel?: string
  /** Skeleton quando true (ex.: kit ainda carregando). */
  isLoading?: boolean
  /** Toast de sucesso já é tratado pelo parent; opcional callback pós-download */
  onDownload?: () => void
  /** Chamado quando o fetch da imagem (path) falha (ex.: 404, thumb excluída). O parent pode limpar o preview. */
  onLoadError?: () => void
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
  downloadUrl,
  isGenerating,
  onRegenerate,
  modelLabel = 'Gemini (Nano Banana)',
  isLoading = false,
  onDownload,
  onLoadError,
}: ThumbnailCardProps) {
  const handleDownload = async () => {
    if (downloadUrl) {
      const token = getStoredToken()
      if (!token) return
      const base = getApiBaseUrl()
      const url = downloadUrl.startsWith('/') ? `${base}${downloadUrl}` : downloadUrl
      try {
        const res = await fetch(url, { headers: { Authorization: `Bearer ${token}` } })
        if (!res.ok) return
        const blob = await res.blob()
        const a = document.createElement('a')
        a.href = URL.createObjectURL(blob)
        a.download = `thumbnail-${Date.now()}.jpg`
        a.click()
        URL.revokeObjectURL(a.href)
        onDownload?.()
      } catch {
        // fallback: se imageUrl for data URL, baixar direto
        if (imageUrl?.startsWith('data:')) downloadImage(imageUrl)
      }
    } else if (imageUrl?.startsWith('data:')) {
      downloadImage(imageUrl)
      onDownload?.()
    }
  }
  const [blobPreviewUrl, setBlobPreviewUrl] = useState<string | null>(null)
  const pathToFetch = downloadUrl || (imageUrl?.startsWith('/') ? imageUrl : null)
  useEffect(() => {
    if (!pathToFetch) {
      setBlobPreviewUrl(null)
      return () => {}
    }
    if (imageUrl?.startsWith('data:')) {
      setBlobPreviewUrl(null)
      return () => {}
    }
    const token = getStoredToken()
    if (!token) return () => {}
    const base = getApiBaseUrl()
    const fullUrl = pathToFetch.startsWith('/') ? `${base}${pathToFetch}` : pathToFetch
    let cancelled = false
    let blobUrl: string | null = null
    const maxRetries = 3
    const delayMs = 800

    const doFetch = (attempt: number): Promise<Blob | null> =>
      fetch(fullUrl, { headers: { Authorization: `Bearer ${token}` } }).then((r) => {
        if (!r.ok) return null
        return r.blob()
      })

    const run = (attempt: number) => {
      doFetch(attempt)
        .then((blob) => {
          if (cancelled) return
          if (blob) {
            blobUrl = URL.createObjectURL(blob)
            setBlobPreviewUrl(blobUrl)
            return
          }
          if (attempt < maxRetries) {
            setTimeout(() => run(attempt + 1), delayMs)
          } else {
            onLoadError?.()
          }
        })
        .catch(() => {
          if (cancelled) return
          if (attempt < maxRetries) {
            setTimeout(() => run(attempt + 1), delayMs)
          } else {
            onLoadError?.()
          }
        })
    }
    run(0)
    return () => {
      cancelled = true
      if (blobUrl) URL.revokeObjectURL(blobUrl)
    }
  }, [pathToFetch, imageUrl, onLoadError])

  const displaySrc = imageUrl?.startsWith('data:')
    ? imageUrl
    : blobPreviewUrl || (imageUrl?.startsWith('/') ? undefined : imageUrl)
  const showSkeleton = isLoading && !imageUrl && !downloadUrl && !isGenerating
  const showGenerating = isGenerating
  const hasPreview = imageUrl?.startsWith('data:') ? true : !!blobPreviewUrl
  const showImage = !showGenerating && (imageUrl || downloadUrl) && hasPreview
  const showLoadingPath = !showGenerating && pathToFetch && !blobPreviewUrl && !imageUrl?.startsWith('data:')
  const showEmpty = !showSkeleton && !showGenerating && !imageUrl && !downloadUrl

  return (
    <div className="card-neon relative w-full max-w-[320px] mx-auto overflow-hidden rounded-xl border bg-card shadow-xl sm:max-w-[400px] md:max-w-[480px] lg:max-w-2xl">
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

      {/* Área da imagem / canvas - aspect-video fixo evita layout shift ao carregar */}
      <div className="relative w-full aspect-video min-h-0 bg-muted flex items-center justify-center overflow-hidden group">
        {showSkeleton ? (
          <div className="absolute inset-0 flex items-center justify-center bg-muted">
            <div className="h-full w-full animate-pulse rounded-none bg-muted/50" />
          </div>
        ) : showGenerating ? (
          <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-muted/90 backdrop-blur-sm">
            <div className="absolute inset-0 overflow-hidden">
              <div className="h-1 w-full bg-linear-to-r from-transparent via-brand to-transparent absolute left-0 right-0 animate-thumb-scan" />
            </div>
            <RefreshCw className="h-12 w-12 text-brand animate-spin mb-4" />
            <p className="text-sm font-medium text-muted-foreground">
              Aplicando regras &quot;The Game&quot;...
            </p>
          </div>
        ) : showLoadingPath ? (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-muted">
            <div className="h-full w-full animate-pulse rounded-none bg-muted/50" />
          </div>
        ) : showImage && displaySrc ? (
          <>
            <img
              src={displaySrc}
              alt="Thumbnail gerada"
              className="absolute inset-0 h-full w-full object-contain transition-transform duration-500 group-hover:scale-[1.02]"
              loading="eager"
              decoding="async"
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
      <div className="flex flex-wrap items-center justify-between gap-2 p-4 bg-muted/20 min-w-0">
        <div className="flex shrink-0 flex-col min-w-0">
          <span className="text-[10px] font-bold uppercase tracking-tighter text-muted-foreground">
            Motor de geração
          </span>
          <span className="truncate text-xs font-mono text-foreground">{modelLabel}</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 min-w-0">
          {showImage && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={handleDownload}
            >
              <Download className="h-4 w-4" />
              {downloadUrl ? 'Baixar imagem' : 'Baixar PNG'}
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
