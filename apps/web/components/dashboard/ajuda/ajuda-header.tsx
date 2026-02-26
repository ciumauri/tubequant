'use client'

import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

export function AjudaHeader() {
  return (
    <div className="space-y-4 text-center" data-slot="ajuda-header">
      <p className="mx-auto max-w-2xl px-1 text-sm text-muted-foreground sm:text-base">
        {t('ajuda.headerDescription', 'Tudo que você precisa saber para usar o TubeQuant como um profissional e extrair o máximo valor da ferramenta.')}
      </p>
    </div>
  )
}
