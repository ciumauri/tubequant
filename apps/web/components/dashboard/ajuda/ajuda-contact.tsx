'use client'

import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { HelpCircle, BookOpen } from 'lucide-react'

export function AjudaContact() {
  return (
    <Card className="border-border bg-surface" data-slot="ajuda-contact">
      <CardContent className="p-8 text-center">
        <h3 className="mb-2 text-xl font-bold text-foreground">
          Ainda precisa de ajuda?
        </h3>
        <p className="mb-6 text-muted-foreground">
          Nossa equipe está disponível para tirar suas dúvidas e ajudar você a
          extrair o máximo do TubeQuant.
        </p>
        <div className="flex justify-center gap-4">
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
      </CardContent>
    </Card>
  )
}
