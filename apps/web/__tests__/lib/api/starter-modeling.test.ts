/**
 * Testes para as funções de modelagem de conteúdo em starter.ts:
 *  - generatePlanDayIdeas (com e sem modeling context)
 *  - generatePlanDayScripts (com e sem modeling context)
 *  - analyzeCTR
 */
import {
  generatePlanDayIdeas,
  generatePlanDayScripts,
  analyzeCTR,
  RetentionValidationError,
  type GenerateDayModelingContext,
  type CTRAdvisorRequest,
  type RetentionValidationResult,
} from '@/lib/api/starter'
import { getStoredToken } from '@/lib/api/auth'

jest.mock('@/lib/api/config', () => ({ getApiBaseUrl: () => 'http://api.test' }))
jest.mock('@/lib/api/auth')

const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>
const BASE = 'http://api.test'

describe('starter modeling API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetStoredToken.mockReturnValue('token')
    global.fetch = jest.fn()
  })

  // ── generatePlanDayIdeas ──────────────────────────────────────────────────

  describe('generatePlanDayIdeas', () => {
    it('chama o endpoint sem body quando não há contexto de modelagem', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ ideas: [], metadata: {} }),
      })
      await generatePlanDayIdeas('plan-1', 9)
      const [url, init] = (global.fetch as jest.Mock).mock.calls[0]
      expect(url).toBe(`${BASE}/api/starter/content-plan/plan-1/days/9/generate-ideas`)
      expect(init.body).toBe(JSON.stringify({}))
    })

    it('envia o contexto de modelagem no body quando fornecido', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ ideas: [], metadata: {} }),
      })
      const modeling: GenerateDayModelingContext = {
        reference_video_id: 'abc123',
        reference_video_title: 'Título de Referência',
        hook_style: 'negativo',
      }
      await generatePlanDayIdeas('plan-1', 9, modeling)
      const [, init] = (global.fetch as jest.Mock).mock.calls[0]
      expect(JSON.parse(init.body)).toMatchObject(modeling)
    })

    it('lança erro quando não autenticado', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generatePlanDayIdeas('plan-1', 9)).rejects.toThrow('Usuário não autenticado')
    })

    it('lança erro quando a resposta não é ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(generatePlanDayIdeas('plan-1', 9)).rejects.toThrow('Falha ao gerar ideias')
    })
  })

  // ── generatePlanDayScripts ────────────────────────────────────────────────

  describe('generatePlanDayScripts', () => {
    it('chama o endpoint sem body quando não há contexto de modelagem', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ videos: [] }),
      })
      await generatePlanDayScripts('plan-1', 9)
      const [, init] = (global.fetch as jest.Mock).mock.calls[0]
      expect(init.body).toBe(JSON.stringify({}))
    })

    it('envia o contexto de modelagem no body quando fornecido', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ videos: [] }),
      })
      const modeling: GenerateDayModelingContext = {
        reference_video_id: 'abc123',
        reference_video_title: 'Ref',
        hook_style: 'beneficio',
      }
      await generatePlanDayScripts('plan-1', 9, modeling)
      const [, init] = (global.fetch as jest.Mock).mock.calls[0]
      expect(JSON.parse(init.body)).toMatchObject(modeling)
    })

    it('propaga mensagem do backend no erro', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 400,
        json: () => Promise.resolve({ detail: 'Gere as ideias primeiro.' }),
      })
      await expect(generatePlanDayScripts('plan-1', 9)).rejects.toThrow('Gere as ideias primeiro.')
    })

    it('HTTP 422 com validação de retenção lança RetentionValidationError tipado', async () => {
      const payload: RetentionValidationResult = {
        is_valid: false,
        skipped: false,
        error_codes: ['ERR_OVERFLOW_BEAT'],
        failed_beat_indices: [0, 2],
        segments: [],
        error_report: 'Reduzir palavras nos beats FAIL.',
        language: 'pt-BR',
        wps_used: 2.4,
        parsed_segment_count: 4,
        beat_count: 4,
      }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 422,
        json: () => Promise.resolve({ detail: payload }),
      })
      let err: unknown
      try {
        await generatePlanDayScripts('plan-1', 9)
      } catch (e) {
        err = e
      }
      expect(err).toBeInstanceOf(RetentionValidationError)
      if (err instanceof RetentionValidationError) {
        expect(err.status).toBe(422)
        expect(err.details).toEqual(payload)
        expect(err.details.failed_beat_indices).toEqual([0, 2])
        expect(err.message).toContain('Reduzir')
      }
    })
  })

  // ── analyzeCTR ────────────────────────────────────────────────────────────

  describe('analyzeCTR', () => {
    const ctrResponse = {
      score: 75,
      clarity: 8,
      curiosity: 7,
      emotion: 6,
      improved_title: 'Título Melhorado',
      thumbnail_concept: 'Elemento visual',
      thumbnail_text: 'NUNCA FAÇA',
      feedback: 'Bom título.',
    }

    it('envia o request e retorna CTRAdvisorResponse', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(ctrResponse),
      })
      const req: CTRAdvisorRequest = { title: 'Meu Título', niche: 'finanças' }
      const result = await analyzeCTR(req)
      const [url, init] = (global.fetch as jest.Mock).mock.calls[0]
      expect(url).toBe(`${BASE}/api/llm/ctr-advisor`)
      expect(JSON.parse(init.body)).toMatchObject(req)
      expect(result).toEqual(ctrResponse)
    })

    it('inclui campos opcionais no body quando fornecidos', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(ctrResponse),
      })
      const req: CTRAdvisorRequest = {
        title: 'Meu Título',
        niche: 'finanças',
        hook_style: 'pergunta',
        reference_video_title: 'Vídeo Ref',
      }
      await analyzeCTR(req)
      const [, init] = (global.fetch as jest.Mock).mock.calls[0]
      const body = JSON.parse(init.body)
      expect(body.hook_style).toBe('pergunta')
      expect(body.reference_video_title).toBe('Vídeo Ref')
    })

    it('lança erro quando não autenticado', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(analyzeCTR({ title: 'T', niche: 'n' })).rejects.toThrow('Usuário não autenticado')
    })

    it('lança erro quando a resposta não é ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(analyzeCTR({ title: 'T', niche: 'n' })).rejects.toThrow('Falha ao analisar CTR')
    })
  })
})
