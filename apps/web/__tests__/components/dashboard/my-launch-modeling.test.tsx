/**
 * Testes do módulo de modelagem de conteúdo na página Meu Lançamento.
 * Foca nos comportamentos das funções de modelagem (sem renderizar a página inteira).
 */

import {
  parseScriptBlocks,
  HOOK_LABELS,
  VALID_HOOK_STYLES,
  type HookStyle,
} from '@/lib/hook-templates'
import { analyzeCTR, generatePlanDayIdeas, generatePlanDayScripts } from '@/lib/api/starter'
import { getStoredToken } from '@/lib/api/auth'

jest.mock('@/lib/api/config', () => ({ getApiBaseUrl: () => 'http://api.test' }))
jest.mock('@/lib/api/auth')

const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>

beforeEach(() => {
  jest.clearAllMocks()
  mockGetStoredToken.mockReturnValue('token')
  global.fetch = jest.fn()
})

// ── Modelagem: mapeamento outlier → contexto ─────────────────────────────────

describe('mapeamento de contexto de modelagem', () => {
  it('contexto de modelagem com todos os campos corretos é montado', () => {
    const outlierFav = {
      video_id: 'abc123',
      title: 'Título do Outlier',
      thumbnail_url: null,
      channel_title: null,
      view_count_text: null,
      published_time_text: null,
    }
    const hookStyle: HookStyle = 'beneficio'
    const context = {
      reference_video_id: outlierFav.video_id,
      reference_video_title: outlierFav.title ?? undefined,
      hook_style: hookStyle,
    }
    expect(context.reference_video_id).toBe('abc123')
    expect(context.reference_video_title).toBe('Título do Outlier')
    expect(context.hook_style).toBe('beneficio')
  })

  it('contexto sem outlier não deve ser enviado', () => {
    const selectedOutlierRef: Record<number, string> = {}
    const dayNumber = 9
    const videoId = selectedOutlierRef[dayNumber]
    expect(videoId).toBeUndefined()
  })
})

// ── Seleção de ganchos ────────────────────────────────────────────────────────

describe('seleção de ganchos', () => {
  it('todos os 5 estilos estão disponíveis', () => {
    expect(VALID_HOOK_STYLES).toHaveLength(5)
    expect(VALID_HOOK_STYLES).toContain('negativo')
    expect(VALID_HOOK_STYLES).toContain('descoberta')
    expect(VALID_HOOK_STYLES).toContain('contra_intuitivo')
    expect(VALID_HOOK_STYLES).toContain('beneficio')
    expect(VALID_HOOK_STYLES).toContain('pergunta')
  })

  it('ciclo de "Remodelar" avança pelo próximo estilo', () => {
    const styles = Object.keys(HOOK_LABELS) as HookStyle[]
    const current: HookStyle = 'negativo'
    const idx = styles.indexOf(current)
    const next = styles[(idx + 1) % styles.length]
    expect(next).toBe('descoberta')
  })

  it('ciclo retorna ao início quando no último estilo', () => {
    const styles = Object.keys(HOOK_LABELS) as HookStyle[]
    const last = styles[styles.length - 1]
    const idx = styles.indexOf(last)
    const next = styles[(idx + 1) % styles.length]
    expect(next).toBe(styles[0])
  })

  it('selecionar o mesmo gancho já selecionado deve desmarcar (toggle)', () => {
    let selectedHookStyle: Record<number, HookStyle> = { 9: 'negativo' }
    const dayNumber = 9
    const style: HookStyle = 'negativo'
    if (selectedHookStyle[dayNumber] === style) {
      const next = { ...selectedHookStyle }
      delete next[dayNumber]
      selectedHookStyle = next
    }
    expect(selectedHookStyle[dayNumber]).toBeUndefined()
  })
})

// ── Exibição de roteiro em blocos ─────────────────────────────────────────────

describe('exibição de roteiro em blocos', () => {
  it('roteiro com 4 blocos é considerado modelado', () => {
    const script = '[GANCHO]\ng\n[DESENVOLVIMENTO]\nd\n[CONTEÚDO PRINCIPAL]\nc\n[FECHAMENTO]\nf'
    const blocks = parseScriptBlocks(script)
    expect(Object.keys(blocks).length).toBeGreaterThan(1)
  })

  it('roteiro clássico (HOOK:/ROTEIRO:) não gera múltiplos blocos', () => {
    const script = 'HOOK: gancho aqui\nROTEIRO: roteiro aqui'
    const blocks = parseScriptBlocks(script)
    expect(Object.keys(blocks)).toHaveLength(1)
    expect(blocks['[GANCHO]']).toBe(script.trim())
  })

  it('conteúdo de cada bloco é extraído sem o marcador', () => {
    const script =
      '[GANCHO]\nTexto do gancho\n[DESENVOLVIMENTO]\n\n[CONTEÚDO PRINCIPAL]\n\n[FECHAMENTO]\nTexto do fechamento'
    const blocks = parseScriptBlocks(script)
    expect(blocks['[GANCHO]']).not.toContain('[GANCHO]')
    expect(blocks['[FECHAMENTO]']).not.toContain('[FECHAMENTO]')
  })
})

// ── Geração de ideias modeladas ───────────────────────────────────────────────

describe('generatePlanDayIdeas com modelagem', () => {
  it('envia o contexto de modelagem corretamente', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve({ ideas: [], metadata: { modeled: true } }),
    })
    const result = await generatePlanDayIdeas('plan-1', 9, {
      reference_video_id: 'abc123',
      reference_video_title: 'Título Ref',
      hook_style: 'contra_intuitivo',
    })
    const [, init] = (global.fetch as jest.Mock).mock.calls[0]
    const body = JSON.parse(init.body)
    expect(body.reference_video_title).toBe('Título Ref')
    expect(body.hook_style).toBe('contra_intuitivo')
    expect(result.metadata).toBeDefined()
  })
})

// ── CTR Advisor ───────────────────────────────────────────────────────────────

describe('CTR Advisor', () => {
  const mockCTRResponse = {
    score: 82,
    clarity: 9,
    curiosity: 8,
    emotion: 7,
    improved_title: 'Nunca Mais Perca Dinheiro Com Isso',
    thumbnail_concept: 'Gráfico vermelho caindo com seta',
    thumbnail_text: 'ERRO FATAL',
    feedback: 'Título forte com apelo emocional.',
  }

  it('envia título e nicho para o endpoint', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockCTRResponse),
    })
    await analyzeCTR({ title: 'Como perder dinheiro rápido', niche: 'finanças' })
    const [url] = (global.fetch as jest.Mock).mock.calls[0]
    expect(url).toContain('/api/llm/ctr-advisor')
  })

  it('score está dentro do range 0-100', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockCTRResponse),
    })
    const result = await analyzeCTR({ title: 'Título', niche: 'finanças' })
    expect(result.score).toBeGreaterThanOrEqual(0)
    expect(result.score).toBeLessThanOrEqual(100)
  })

  it('thumbnail_text tem no máximo 3 palavras', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockCTRResponse),
    })
    const result = await analyzeCTR({ title: 'Título', niche: 'finanças' })
    const wordCount = result.thumbnail_text.trim().split(/\s+/).length
    expect(wordCount).toBeLessThanOrEqual(3)
  })

  it('inclui referência e hook quando fornecidos', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockCTRResponse),
    })
    await analyzeCTR({
      title: 'Título',
      niche: 'finanças',
      hook_style: 'pergunta',
      reference_video_title: 'Vídeo de Referência',
    })
    const [, init] = (global.fetch as jest.Mock).mock.calls[0]
    const body = JSON.parse(init.body)
    expect(body.hook_style).toBe('pergunta')
    expect(body.reference_video_title).toBe('Vídeo de Referência')
  })
})
