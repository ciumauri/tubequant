/**
 * Tests for starter LLM API functions (generateVideoScript, generateVideoTitles, generateVideoIdeas)
 */
import {
  generateVideoScript,
  generateVideoTitles,
  generateVideoIdeas,
} from '@/lib/api/starter'
import { getStoredToken } from '@/lib/api/auth'

jest.mock('@/lib/api/config', () => ({ getApiBaseUrl: () => 'http://api.test' }))
jest.mock('@/lib/api/auth')

const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>
const BASE = 'http://api.test'

describe('starter LLM API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetStoredToken.mockReturnValue('token')
    global.fetch = jest.fn()
  })

  describe('generateVideoScript', () => {
    it('returns script on success', async () => {
      const payload = { script: 'Intro...', metadata: { tokens_used: 100, niche: '', subniche: '', duration_minutes: 10, style: '', provider: '', model: '', cost_usd: '' } }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generateVideoScript({
        niche: 'Tech',
        subniche: 'Dev',
        duration_minutes: 10,
        style: 'educational',
      })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/llm/generate-script`,
        expect.objectContaining({ method: 'POST', body: expect.any(String) })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generateVideoScript({ niche: 'x', subniche: 'y' })).rejects.toThrow('Usuário não autenticado')
      expect(fetch).not.toHaveBeenCalled()
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(generateVideoScript({ niche: 'x', subniche: 'y' })).rejects.toThrow('Falha ao gerar script')
    })
  })

  describe('generateVideoTitles', () => {
    it('returns titles on success', async () => {
      const payload = { titles: ['T1', 'T2'], metadata: { tokens_used: 50, topic: '', niche: '', count_requested: 5, provider: '', model: '', cost_usd: '' } }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generateVideoTitles({ topic: 'React', niche: 'Tech' })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/llm/generate-titles`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generateVideoTitles({ topic: 'x', niche: 'y' })).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(generateVideoTitles({ topic: 'x', niche: 'y' })).rejects.toThrow('Falha ao gerar títulos')
    })
  })

  describe('generateVideoIdeas', () => {
    it('returns ideas on success', async () => {
      const payload = {
        ideas: [{ title: 'I1', description: 'D1', viral_potential: 7, estimated_views: '5k', difficulty: 'medium' }],
        metadata: { tokens_used: 80, niche: '', subniche: '', content_type: '', count_requested: 5, provider: '', model: '', cost_usd: '' },
      }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generateVideoIdeas({ niche: 'Tech', subniche: 'Dev', content_type: 'video' })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/llm/generate-ideas`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generateVideoIdeas({ niche: 'x', subniche: 'y', content_type: 'video' })).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(generateVideoIdeas({ niche: 'x', subniche: 'y', content_type: 'video' })).rejects.toThrow('Falha ao gerar ideias')
    })
  })
})
