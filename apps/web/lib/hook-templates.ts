/**
 * Templates de gancho viral para modelagem de roteiros.
 * Espelha HOOK_TEMPLATES do backend (apps/api/app/api/llm.py).
 */

export type HookStyle =
  | 'negativo'
  | 'descoberta'
  | 'contra_intuitivo'
  | 'beneficio'
  | 'pergunta'

export const VALID_HOOK_STYLES: HookStyle[] = [
  'negativo',
  'descoberta',
  'contra_intuitivo',
  'beneficio',
  'pergunta',
]

export interface HookTemplateInfo {
  label: string
  template: string
  description: string
  emoji: string
}

export const HOOK_LABELS: Record<HookStyle, HookTemplateInfo> = {
  negativo: {
    label: 'Resultado Negativo',
    template: 'Pare de [Ação] se não quiser destruir o seu [Resultado].',
    description: 'O cérebro reage 3× mais rápido ao medo de perda do que ao ganho',
    emoji: '⚠️',
  },
  descoberta: {
    label: 'Descoberta Acidental',
    template: 'Eu testei [X] por [Tempo] e o que descobri vai mudar tudo.',
    description: 'Cria autoridade — você fez o trabalho duro por eles',
    emoji: '🔍',
  },
  contra_intuitivo: {
    label: 'Contra-Intuitivo',
    template: 'Todo mundo diz [A], mas o segredo real é [B].',
    description: 'Desafia o senso comum e cria loop de curiosidade',
    emoji: '🔄',
  },
  beneficio: {
    label: 'Benefício Imediato',
    template: 'Como saí de [A] para [B] com uma técnica simples.',
    description: 'Promessa clara com prova social nos primeiros 5 segundos',
    emoji: '🚀',
  },
  pergunta: {
    label: 'Pergunta Provocativa',
    template: 'Você já se perguntou por que [Resultado Grande] acontece?',
    description: 'Força o espectador a responder mentalmente — loop aberto',
    emoji: '❓',
  },
}

/** Marcadores de bloco do roteiro modelado — sincronizados com o backend. */
export const SCRIPT_BLOCK_MARKERS = [
  '[GANCHO]',
  '[DESENVOLVIMENTO]',
  '[CONTEÚDO PRINCIPAL]',
  '[FECHAMENTO]',
] as const

export type ScriptBlockMarker = typeof SCRIPT_BLOCK_MARKERS[number]

export interface ScriptBlockConfig {
  color: string
  bg: string
  border: string
  emoji: string
  label: string
}

export const SCRIPT_BLOCK_CONFIG: Record<ScriptBlockMarker, ScriptBlockConfig> = {
  '[GANCHO]': {
    color: 'text-orange-500',
    bg: 'bg-orange-500/10',
    border: 'border-orange-500/30',
    emoji: '🪝',
    label: 'Gancho',
  },
  '[DESENVOLVIMENTO]': {
    color: 'text-blue-500',
    bg: 'bg-blue-500/10',
    border: 'border-blue-500/30',
    emoji: '📖',
    label: 'Desenvolvimento',
  },
  '[CONTEÚDO PRINCIPAL]': {
    color: 'text-green-500',
    bg: 'bg-green-500/10',
    border: 'border-green-500/30',
    emoji: '🎯',
    label: 'Conteúdo Principal',
  },
  '[FECHAMENTO]': {
    color: 'text-purple-500',
    bg: 'bg-purple-500/10',
    border: 'border-purple-500/30',
    emoji: '🔔',
    label: 'Fechamento',
  },
}

/**
 * Divide o script modelado nos 4 blocos estruturados.
 * Retorna objeto com chave = marcador e valor = conteúdo do bloco.
 * Se não encontrar marcadores, retorna o script completo no bloco [GANCHO].
 */
export function parseScriptBlocks(script: string): Partial<Record<ScriptBlockMarker, string>> {
  const result: Partial<Record<ScriptBlockMarker, string>> = {}
  const upper = script.toUpperCase()

  const hasBlocks = SCRIPT_BLOCK_MARKERS.some(m => upper.includes(m))
  if (!hasBlocks) {
    result['[GANCHO]'] = script.trim()
    return result
  }

  for (let i = 0; i < SCRIPT_BLOCK_MARKERS.length; i++) {
    const marker = SCRIPT_BLOCK_MARKERS[i]
    const start = upper.indexOf(marker)
    if (start === -1) continue
    const contentStart = start + marker.length

    // Encontrar o próximo marcador que realmente existe no script
    let end = script.length
    for (let j = i + 1; j < SCRIPT_BLOCK_MARKERS.length; j++) {
      const pos = upper.indexOf(SCRIPT_BLOCK_MARKERS[j])
      if (pos !== -1) {
        end = pos
        break
      }
    }

    result[marker] = script.slice(contentStart, end).trim()
  }

  return result
}
