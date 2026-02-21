'use client'

import { Button } from '@/components/ui/button'
import { HelpCircle, BookOpen } from 'lucide-react'

export function AjudaContact() {
  return (
    <div
      className="rounded-xl border border-border bg-surface-raised p-8 text-center transition-all duration-300 hover:border-brand/20"
      data-slot="ajuda-contact"
    >
      <h3 className="mb-2 text-xl font-bold text-foreground">
        Ainda precisa de ajuda?
      </h3>
      <p className="mb-6 text-foreground-subtle">
        Nossa equipe está disponível para tirar suas dúvidas e ajudar você a
        extrair o máximo do TubeQuant.
      </p>
      <div className="flex flex-wrap justify-center gap-4">
        <Button className="bg-brand text-brand-foreground hover:bg-brand/90">
          <HelpCircle className="mr-2 size-4" />
          Chat de Suporte
        </Button>
        <Button
          variant="outline"
          className="border-border text-foreground hover:bg-accent"
        >
          <BookOpen className="mr-2 size-4" />
          Documentação Completa
        </Button>
      </div>
    </div>
  )
}
