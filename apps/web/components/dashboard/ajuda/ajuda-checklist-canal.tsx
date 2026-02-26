'use client'

import { Youtube, Check } from 'lucide-react'

const CHANNEL_CHECKLIST = [
  'Criar conta Google',
  'Criar canal',
  'Adicionar foto de perfil',
  'Adicionar arte do canal (banner)',
  'Adicionar watermark',
  'Verificar canal com telefone',
  'Fazer verificação adicional',
  'Escrever descrição',
  'Escolher país',
  'Adicionar palavras-chave do canal',
  'Adicionar link de inscrição automática',
  'Escolher padrões de upload (categoria e idioma do vídeo)',
  'Se "feito para crianças": configurar declaração',
  'Colocar seção "uploads mais populares"',
  'Gerenciar permissões',
] as const

export function AjudaChecklistCanal() {
  return (
    <div
      className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:border-brand/20"
      data-slot="ajuda-checklist-canal"
    >
      <div className="flex items-center gap-2">
        <Youtube className="size-5 text-brand" />
        <h3 className="font-semibold text-foreground">Checklist: configurar seu canal</h3>
      </div>
      <p className="mt-2 text-sm text-foreground-subtle">
        Use esta lista ao criar ou otimizar seu canal no YouTube para garantir que nada importante fique de fora.
      </p>
      <ul className="mt-4 space-y-2">
        {CHANNEL_CHECKLIST.map((item, i) => (
          <li key={i} className="flex items-center gap-2 text-sm text-foreground">
            <Check className="size-4 shrink-0 text-brand" />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
