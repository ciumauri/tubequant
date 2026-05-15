'use client'

import { useSearchParams } from 'next/navigation'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { VideoSearchLive } from '@/components/dashboard/video-search-live'

export function NicheExplorer() {
  useLocale()
  const searchParams = useSearchParams()
  const launchIdFromUrl = searchParams.get('launch_id') ?? ''
  const initialQuery = searchParams.get('q') ?? ''
  const initialCountry = searchParams.get('country') ?? undefined
  const initialGlobalMode = searchParams.get('global') === '1'
  const fromKeywordAnalyzer = Boolean(initialQuery && (initialCountry || searchParams.get('global') !== null))

  return (
    <div data-slot="niche-explorer" className="flex min-w-0 flex-col gap-6">
      <div className="card-neon rounded-xl border bg-surface-raised p-4 sm:p-6">
        <h2 className="mb-2 text-xl font-semibold text-foreground">
          {t('pages.niches.explorerTitle', 'Explorador de Nichos')}
        </h2>
        <p className="mb-6 text-sm text-foreground-subtle">
          {launchIdFromUrl
            ? t(
                'pages.niches.videoSearchDescLive',
                'Busca em tempo real no YouTube; os resultados alimentam o índice global de discovery. Pesquise termos, veja Magic Score e favorite vídeos para o seu lançamento (Dia 1).',
              )
            : t(
                'pages.niches.videoSearchDescPublic',
                'Busca em tempo real no YouTube (também atualiza o índice de vídeos em Descoberta). Digite um termo e clique em Buscar.',
              )}
        </p>
        <VideoSearchLive
          initialQuery={initialQuery}
          initialCountry={initialCountry}
          initialGlobalMode={initialGlobalMode}
          initialOutliersOnly={fromKeywordAnalyzer && initialGlobalMode}
        />
      </div>
    </div>
  )
}
