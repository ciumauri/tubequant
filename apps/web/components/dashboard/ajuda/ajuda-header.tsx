'use client'

import { HelpCircle } from 'lucide-react'

export function AjudaHeader() {
  return (
    <div className="space-y-4 text-center" data-slot="ajuda-header">
      <div className="flex justify-center">
        <div className="rounded-full border border-border bg-surface p-3">
          <HelpCircle className="size-8 text-brand" />
        </div>
      </div>
      <h1 className="text-2xl font-bold text-foreground sm:text-3xl">Central de Ajuda</h1>
      <p className="mx-auto max-w-2xl px-1 text-sm text-muted-foreground sm:text-base">
        Tudo que você precisa saber para usar o TubeQuant como um profissional e
        extrair o máximo valor da ferramenta.
      </p>
    </div>
  )
}
