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

export function isHookStyle(value: unknown): value is HookStyle {
  return typeof value === 'string' && VALID_HOOK_STYLES.includes(value as HookStyle);
}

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

/** Normaliza variantes de marcador (ex.: CONTEUDO sem acento) para o formato canônico. */
export function normalizeMarkdownMarkers(s: string): string {
  let t = s.replace(/\[(CONTEUDO|CONTEÚDO)\s+PRINCIPAL\]/gi, '[CONTEÚDO PRINCIPAL]')
  // Francês / Gemini: «développement» → typos comuns
  t = t.replace(/\[DESENVOLOPPEMENT\]/gi, '[DESENVOLVIMENTO]')
  t = t.replace(/\[DESENVOLOPEMENT\]/gi, '[DESENVOLVIMENTO]')
  t = t.replace(/\[DESENVOLVEMENT\]/gi, '[DESENVOLVIMENTO]')
  t = t.replace(/\[DESENVOLVEMEMT\]/gi, '[DESENVOLVIMENTO]')
  const dupDe =
    /(\[DESENVOLVIMENTO\])([\s\S]*?)(\n\s*\[DESENVOLVIMENTO\]\s*\n\s*)(?=\[(?:CONTEÚDO|CONTEUDO)\s+PRINCIPAL\])/gi
  let prev = ''
  while (prev !== t) {
    prev = t
    t = t.replace(dupDe, '$1$2')
  }
  t = t.replace(/\s*\[FECHEMENT\]\s*/g, '\n\n[FECHAMENTO]\n')
  t = t.replace(/\s*\[FERMETURE\]\s*/g, '\n\n[FECHAMENTO]\n')
  let prevFe = ''
  while (prevFe !== t) {
    prevFe = t
    t = t.replace(/\n\s*\[FECHAMENTO\]\s*\n\s*\[FECHAMENTO\]/gi, '\n[FECHAMENTO]')
  }
  return t
}

/** True se os 4 blocos obrigatórios aparecem no texto (com variação de acento no meio). */
export function hasAllStructuredMarkers(text: string): boolean {
  const u = text.toUpperCase()
  return (
    u.includes('[GANCHO]') &&
    u.includes('[DESENVOLVIMENTO]') &&
    (u.includes('[CONTEÚDO PRINCIPAL]') || u.includes('[CONTEUDO PRINCIPAL]')) &&
    u.includes('[FECHAMENTO]')
  )
}

/**
 * Monta os 4 marcadores a partir de texto contínuo ou incompleto (espelha ensure_modeled_script_markers do backend).
 */
export function ensureScriptMarkersForDisplay(fullText: string, hookHint = ''): string {
  const t0 = (fullText || '').trim()
  const h0 = (hookHint || '').trim()
  if (!t0) {
    if (h0) {
      return (
        `[GANCHO]\n${h0}\n\n[DESENVOLVIMENTO]\n\n` +
        `[CONTEÚDO PRINCIPAL]\n\n[FECHAMENTO]\n`
      )
    }
    return ''
  }
  let t = normalizeMarkdownMarkers(t0)
  if (hasAllStructuredMarkers(t)) return t

  const h = (hookHint || '').trim()
  let body = t
  if (h.length > 15) {
    const lowH = h.toLowerCase()
    const firstBlk = body.includes('\n\n')
      ? body.split('\n\n')[0]!.trim()
      : body.split('\n')[0]!.trim()
    const lowFirst = firstBlk.toLowerCase()
    const headH = lowH.slice(0, Math.min(60, lowH.length))
    if (
      lowFirst.startsWith(lowH.slice(0, Math.min(80, lowH.length))) ||
      (headH.length > 0 && lowFirst.includes(headH))
    ) {
      body = body.slice(firstBlk.length).replace(/^\n+/, '').trim()
    }
  }
  const paras = body.split(/\n\s*\n+/).map(p => p.trim()).filter(Boolean)
  let gancho = h || paras[0] || t.slice(0, 500)
  let restParas: string[]
  if (h) {
    restParas = [...paras]
    if (
      restParas.length &&
      (restParas[0] === h ||
        restParas[0]!.includes(h) ||
        h.includes(restParas[0]!.slice(0, Math.min(100, restParas[0]!.length))))
    ) {
      restParas = restParas.slice(1)
    }
  } else {
    restParas = paras.length > 1 ? paras.slice(1) : []
  }
  if (!restParas.length) {
    return (
      `[GANCHO]\n${gancho}\n\n[DESENVOLVIMENTO]\n\n` +
      `[CONTEÚDO PRINCIPAL]\n\n[FECHAMENTO]\n`
    )
  }
  const k = restParas.length
  let dev = ''
  let cont = ''
  let fech = ''
  if (k === 1) {
    cont = restParas[0]!
  } else if (k === 2) {
    dev = restParas[0]!
    cont = restParas[1]!
  } else if (k === 3) {
    dev = restParas[0]!
    cont = restParas[1]!
    fech = restParas[2]!
  } else {
    const i1 = Math.max(1, Math.floor(k / 3))
    const i2 = Math.max(i1 + 1, Math.floor((2 * k) / 3))
    dev = restParas.slice(0, i1).join('\n\n')
    cont = restParas.slice(i1, i2).join('\n\n')
    fech = restParas.slice(i2).join('\n\n')
  }
  return (
    `[GANCHO]\n${gancho}\n\n[DESENVOLVIMENTO]\n${dev}\n\n` +
    `[CONTEÚDO PRINCIPAL]\n${cont}\n\n[FECHAMENTO]\n${fech}`
  ).trim()
}

/** Texto pronto para parse: sempre com 4 marcadores quando há conteúdo. */
export function scriptForStructuredDisplay(raw: string, hookHint?: string): string {
  const s = (raw || '').trim()
  if (!s) return ''
  const normalized = normalizeMarkdownMarkers(s)
  if (hasAllStructuredMarkers(normalized)) return normalized
  return ensureScriptMarkersForDisplay(normalized, hookHint ?? '')
}

/** Índice case-insensitive (posições alinhadas com a string original). */
function indexOfMarker(haystack: string, marker: string, fromIndex = 0): number {
  const slice = haystack.slice(fromIndex)
  const idx = slice.toUpperCase().indexOf(marker.toUpperCase())
  return idx === -1 ? -1 : fromIndex + idx
}

/**
 * Divide o script modelado nos 4 blocos estruturados.
 * Varredura sequencial: evita `indexOf` global que associava blocos ao marcador errado.
 */
export function parseScriptBlocks(script: string): Partial<Record<ScriptBlockMarker, string>> {
  const result: Partial<Record<ScriptBlockMarker, string>> = {}
  const normalized = normalizeMarkdownMarkers(script.trim())

  const hasBlocks = SCRIPT_BLOCK_MARKERS.some(m => indexOfMarker(normalized, m) !== -1)
  if (!hasBlocks) {
    result['[GANCHO]'] = normalized
    return result
  }

  let searchPos = 0
  for (let i = 0; i < SCRIPT_BLOCK_MARKERS.length; i++) {
    const marker = SCRIPT_BLOCK_MARKERS[i]
    const start = indexOfMarker(normalized, marker, searchPos)
    if (start === -1) {
      if (i === 0) {
        result['[GANCHO]'] = normalized
        return result
      }
      break
    }
    const contentStart = start + marker.length
    let end = normalized.length
    if (i + 1 < SCRIPT_BLOCK_MARKERS.length) {
      const candidates = SCRIPT_BLOCK_MARKERS.slice(i + 1)
      let best = -1
      for (const nm of candidates) {
        const p = indexOfMarker(normalized, nm, contentStart)
        if (p !== -1 && (best === -1 || p < best)) best = p
      }
      if (best !== -1) end = best
    }
    result[marker] = normalized.slice(contentStart, end).trim()
    searchPos = end
  }

  return result
}
