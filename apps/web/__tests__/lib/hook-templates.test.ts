/**
 * Testes para lib/hook-templates.ts — constantes e parseScriptBlocks.
 */
import {
  HOOK_LABELS,
  VALID_HOOK_STYLES,
  SCRIPT_BLOCK_MARKERS,
  SCRIPT_BLOCK_CONFIG,
  parseScriptBlocks,
  type HookStyle,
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
  })
})
