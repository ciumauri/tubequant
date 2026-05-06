/**
 * Testes para lib/hook-templates.ts — constantes e parseScriptBlocks.
 */
import {
  HOOK_LABELS,
  VALID_HOOK_STYLES,
  SCRIPT_BLOCK_MARKERS,
  SCRIPT_BLOCK_CONFIG,
  parseScriptBlocks,
  normalizeMarkdownMarkers,
  hasAllStructuredMarkers,
  ensureScriptMarkersForDisplay,
  scriptForStructuredDisplay,
} from '@/lib/hook-templates'

describe('hook-templates', () => {
  describe('HOOK_LABELS', () => {
    it('contém todos os 5 estilos de gancho', () => {
      expect(Object.keys(HOOK_LABELS)).toHaveLength(5)
    })

    it('cada estilo tem label, template, description e emoji', () => {
      for (const [key, val] of Object.entries(HOOK_LABELS)) {
        expect(val.label.length).toBeGreaterThan(0)
        expect(val.template.length).toBeGreaterThan(0)
        expect(val.description.length).toBeGreaterThan(0)
        expect(val.emoji.length).toBeGreaterThan(0)
      }
    })

    it('VALID_HOOK_STYLES contém as mesmas chaves que HOOK_LABELS', () => {
      expect(VALID_HOOK_STYLES).toEqual(expect.arrayContaining(Object.keys(HOOK_LABELS)))
      expect(VALID_HOOK_STYLES).toHaveLength(Object.keys(HOOK_LABELS).length)
    })
  })

  describe('SCRIPT_BLOCK_CONFIG', () => {
    it('contém configuração para cada marcador de bloco', () => {
      for (const marker of SCRIPT_BLOCK_MARKERS) {
        expect(SCRIPT_BLOCK_CONFIG[marker]).toBeDefined()
        const cfg = SCRIPT_BLOCK_CONFIG[marker]
        expect(cfg.label.length).toBeGreaterThan(0)
        expect(cfg.emoji.length).toBeGreaterThan(0)
        expect(cfg.color).toContain('text-')
        expect(cfg.bg).toContain('bg-')
        expect(cfg.border).toContain('border-')
      }
    })
  })

  describe('parseScriptBlocks', () => {
    it('divide script modelado nos 4 blocos corretamente', () => {
      const script = `[GANCHO]\nTexto do gancho\n[DESENVOLVIMENTO]\nTexto de desenv.\n[CONTEÚDO PRINCIPAL]\nPrincipal\n[FECHAMENTO]\nFechamento`
      const result = parseScriptBlocks(script)
      expect(result['[GANCHO]']).toBe('Texto do gancho')
      expect(result['[DESENVOLVIMENTO]']).toBe('Texto de desenv.')
      expect(result['[CONTEÚDO PRINCIPAL]']).toBe('Principal')
      expect(result['[FECHAMENTO]']).toBe('Fechamento')
    })

    it('normaliza DESENVOLVEMENT + bloco DESENVOLVIMENTO duplicado vazio', () => {
      const script =
        '[GANCHO]\nA\n[DESENVOLVEMENT]\nB\n[DESENVOLVIMENTO]\n\n[CONTEÚDO PRINCIPAL]\nC\n[FECHAMENTO]\nE'
      const result = parseScriptBlocks(script)
      expect(result['[DESENVOLVIMENTO]']).toBe('B')
      expect(result['[CONTEÚDO PRINCIPAL]']).toBe('C')
      expect(result['[FECHAMENTO]']).toBe('E')
    })

    it('normaliza FECHEMENT inline para secção FECHAMENTO', () => {
      const script =
        '[GANCHO]\na\n[DESENVOLVIMENTO]\nb\n[CONTEÚDO PRINCIPAL]\nc. [FECHEMENT] d\n[FECHAMENTO]\n'
      const result = parseScriptBlocks(script)
      expect(result['[FECHAMENTO]']).toContain('d')
    })

    it('normaliza DESENVOLOPPEMENT e FERMETURE (typos FR do Gemini)', () => {
      const script =
        '[GANCHO]\nx\n[DESENVOLOPPEMENT]\ndev text\n[DESENVOLVIMENTO]\n\n[CONTEÚDO PRINCIPAL]\nmain\n[FERMETURE]\nclose\n[FECHAMENTO]\n'
      const result = parseScriptBlocks(script)
      expect(result['[DESENVOLVIMENTO]']).toContain('dev text')
      expect(result['[CONTEÚDO PRINCIPAL]']).toContain('main')
      expect(result['[FECHAMENTO]']).toMatch(/close/)
    })

    it('retorna o script completo no [GANCHO] quando não há marcadores', () => {
      const script = 'Texto sem marcadores de bloco.'
      const result = parseScriptBlocks(script)
      expect(result['[GANCHO]']).toBe(script)
      expect(result['[DESENVOLVIMENTO]']).toBeUndefined()
    })

    it('é case-insensitive para os marcadores', () => {
      const script = '[gancho]\nTexto gancho\n[desenvolvimento]\nTexto desenv'
      const result = parseScriptBlocks(script)
      expect(result['[GANCHO]']).toBe('Texto gancho')
      expect(result['[DESENVOLVIMENTO]']).toBe('Texto desenv')
    })

    it('lida com script vazio sem lançar erro', () => {
      const result = parseScriptBlocks('')
      expect(result['[GANCHO]']).toBe('')
    })

    it('ignora conteúdo antes do primeiro marcador', () => {
      const script = 'Texto pré-amble.\n[GANCHO]\nGancho real\n[FECHAMENTO]\nFechamento'
      const result = parseScriptBlocks(script)
      expect(result['[GANCHO]']).toBe('Gancho real')
    })

    it('o bloco [FECHAMENTO] captura até o fim do script', () => {
      const script = '[GANCHO]\ng\n[DESENVOLVIMENTO]\nd\n[CONTEÚDO PRINCIPAL]\nc\n[FECHAMENTO]\nFechamento linha1\nFechamento linha2'
      const result = parseScriptBlocks(script)
      expect(result['[FECHAMENTO]']).toContain('Fechamento linha1')
      expect(result['[FECHAMENTO]']).toContain('Fechamento linha2')
    })

    it('normaliza [CONTEUDO PRINCIPAL] sem acento', () => {
      const s = '[GANCHO]\na\n[CONTEUDO PRINCIPAL]\nb\n[FECHAMENTO]\nc'
      expect(normalizeMarkdownMarkers(s)).toContain('[CONTEÚDO PRINCIPAL]')
    })
  })

  describe('hasAllStructuredMarkers', () => {
    it('retorna true quando os 4 blocos existem (com ou sem acento no meio)', () => {
      const full = '[GANCHO]\nx\n[DESENVOLVIMENTO]\ny\n[CONTEUDO PRINCIPAL]\nz\n[FECHAMENTO]\nw'
      expect(hasAllStructuredMarkers(full)).toBe(true)
    })

    it('retorna false se faltar bloco', () => {
      expect(hasAllStructuredMarkers('[GANCHO]\nonly')).toBe(false)
    })
  })

  describe('ensureScriptMarkersForDisplay', () => {
    it('retorna vazio sem texto e sem hook', () => {
      expect(ensureScriptMarkersForDisplay('', '')).toBe('')
    })

    it('monta só gancho quando há hookHint e texto vazio', () => {
      const out = ensureScriptMarkersForDisplay('', 'Gancho curto forte aqui')
      expect(out).toContain('[GANCHO]')
      expect(out).toContain('Gancho curto forte aqui')
    })

    it('retorna texto inalterado se já tem os 4 marcadores', () => {
      const s =
        '[GANCHO]\na\n[DESENVOLVIMENTO]\nb\n[CONTEÚDO PRINCIPAL]\nc\n[FECHAMENTO]\nd'
      expect(ensureScriptMarkersForDisplay(s)).toBe(normalizeMarkdownMarkers(s))
    })

    it('distribui parágrafos em blocos (1 parágrafo restante = só principal)', () => {
      const out = ensureScriptMarkersForDisplay('Só um bloco de corpo longo sem marcadores.')
      expect(out).toContain('[GANCHO]')
      expect(out).toContain('[CONTEÚDO PRINCIPAL]')
    })

    it('distribui 2 parágrafos em dev + principal', () => {
      const body = 'P1 intro\n\nP2 core content here'
      const out = ensureScriptMarkersForDisplay(body, '')
      expect(out).toContain('[DESENVOLVIMENTO]')
      expect(out).toContain('P1 intro')
      expect(out).toContain('P2 core')
    })

    it('distribui 3 parágrafos (gancho + dois blocos seguintes)', () => {
      const body = 'A\n\nB\n\nC'
      const out = ensureScriptMarkersForDisplay(body, '')
      expect(out).toMatch(/\[GANCHO\][\s\S]*A/)
      expect(out).toMatch(/\[DESENVOLVIMENTO\][\s\S]*B/)
      expect(out).toMatch(/\[CONTEÚDO PRINCIPAL\][\s\S]*C/)
    })

    it('distribui 4+ parágrafos em fatias', () => {
      const body = 'P1\n\nP2\n\nP3\n\nP4\n\nP5'
      const out = ensureScriptMarkersForDisplay(body, '')
      expect(out).toContain('[FECHAMENTO]')
      expect(out).toContain('P5')
    })

    it('remove primeiro parágrafo duplicado do hook quando hookHint longo casa', () => {
      const hook =
        'Este é um gancho bem longo para teste de prefixo e remoção do primeiro bloco'
      const text = `${hook}\n\nResto um\n\nResto dois\n\nResto três`
      const out = ensureScriptMarkersForDisplay(text, hook)
      expect(out).toContain('[GANCHO]')
      expect(out).toContain('Resto um')
    })
  })

  describe('scriptForStructuredDisplay', () => {
    it('retorna vazio para entrada vazia', () => {
      expect(scriptForStructuredDisplay('')).toBe('')
    })

    it('delega para ensure quando sem marcadores', () => {
      const r = scriptForStructuredDisplay('Linha única de roteiro.')
      expect(r).toContain('[GANCHO]')
    })

    it('passa hookHint', () => {
      const r = scriptForStructuredDisplay('corpo', 'meu gancho')
      expect(r).toContain('meu gancho')
    })
  })
})
