/**
 * Tests for starter API (non-LLM): niches, content plans, recommendations, etc.
 */
import {
  getNiches,
  getNicheById,
  getSubnichesByNicheId,
  getVideoFormatsBySubnicheId,
  getScrapedNiches,
  getScrapedSubniches,
  getRecommendations,
  generateContentPlan,
  getContentPlanStatus,
  getContentPlans,
  getContentPlanById,
  updateContentPlanProgress,
  getContentPlanProgress,
  deleteContentPlan,
  generateDayVariation,
} from '@/lib/api/starter'
import { getStoredToken } from '@/lib/api/auth'

jest.mock('@/lib/api/config', () => ({ API_BASE_URL: 'http://api.test' }))
jest.mock('@/lib/api/auth')

const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>
const BASE = 'http://api.test'

describe('starter API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetStoredToken.mockReturnValue('token')
    global.fetch = jest.fn()
  })

  describe('getNiches', () => {
    it('returns niches on success', async () => {
      const payload = { niches: [], total: 0 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getNiches()
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/niches?`, expect.any(Object))
    })

    it('appends params when provided', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ niches: [], total: 0 }) })
      await getNiches({ limit: 10, category: 'Tech', min_score: 50 })
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/niches?limit=10&category=Tech&min_score=50`,
        expect.any(Object)
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getNiches()).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getNiches()).rejects.toThrow('Failed to fetch niches')
    })
  })

  describe('getNicheById', () => {
    it('returns niche on success', async () => {
      const payload = { id: '1', name: 'Tech', created_at: '' }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getNicheById(1)
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/niches/1`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getNicheById(1)).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getNicheById(1)).rejects.toThrow('Failed to fetch niche')
    })
  })

  describe('getSubnichesByNicheId', () => {
    it('returns subniches on success', async () => {
      const payload = { subniches: [], total: 0 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getSubnichesByNicheId(5)
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/niches/5/subniches?`, expect.any(Object))
    })

    it('appends limit/offset when provided', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ subniches: [], total: 0 }) })
      await getSubnichesByNicheId(5, { limit: 20, offset: 10 })
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/niches/5/subniches?limit=20&offset=10`,
        expect.any(Object)
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getSubnichesByNicheId(5)).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getSubnichesByNicheId(5)).rejects.toThrow('Failed to fetch subniches')
    })
  })

  describe('getVideoFormatsBySubnicheId', () => {
    it('returns formats on success', async () => {
      const payload = { formats: [], total: 0 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getVideoFormatsBySubnicheId(10)
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/subniches/10/formats?`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getVideoFormatsBySubnicheId(10)).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getVideoFormatsBySubnicheId(10)).rejects.toThrow('Failed to fetch video formats')
    })
  })

  describe('getScrapedNiches', () => {
    it('returns data on success', async () => {
      const payload = [{ source: 'Gaming', video_count: 100 }]
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getScrapedNiches()
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/dashboard/scraped-videos/niches`, expect.any(Object))
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getScrapedNiches()).rejects.toThrow('Failed to fetch scraped niches')
    })
  })

  describe('getScrapedSubniches', () => {
    it('returns subniches and total on success', async () => {
      const payload = [{ source: 'FPS', parent_niche: 'Gaming', video_count: 50 }]
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getScrapedSubniches()
      expect(result).toEqual({ subniches: payload, total: 1 })
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/dashboard/scraped-videos/subniches`, expect.any(Object))
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getScrapedSubniches()).rejects.toThrow('Failed to fetch scraped subniches')
    })
  })

  describe('getRecommendations', () => {
    it('returns recommendations on success', async () => {
      const payload = { niches: [], subniches: [], total_results: 0, filters_applied: {} }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getRecommendations({ goal: 'income', country: 'BR', language: 'pt' })
      expect(result).toEqual(payload)
      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain(BASE)
      expect(url).toContain('goal=income')
      expect(url).toContain('country=BR')
      expect(url).toContain('language=pt')
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getRecommendations({})).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getRecommendations({})).rejects.toThrow('Failed to get recommendations')
    })
  })

  describe('generateContentPlan', () => {
    it('returns plan on success', async () => {
      const payload = { plan: { id: 'p1', user_id: 'u1', niche_id: 1, period_days: 21, plan_json: '{}', created_at: '' }, estimated_videos: 21, difficulty_level: 'easy', success_probability: 0.8 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generateContentPlan({ niche_id: 'Tech', period_days: 21 })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/content-plan`,
        expect.objectContaining({ method: 'POST', body: expect.any(String) })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generateContentPlan({ niche_id: 'x' })).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(generateContentPlan({ niche_id: 'x' })).rejects.toThrow('Failed to generate content plan')
    })
  })

  describe('getContentPlanStatus', () => {
    it('returns status on success', async () => {
      const payload = { has_session: true, has_plan: false }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getContentPlanStatus()
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/content-plan/status`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getContentPlanStatus()).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getContentPlanStatus()).rejects.toThrow('Failed to fetch content plan status')
    })
  })

  describe('getContentPlans', () => {
    it('returns plans on success', async () => {
      const payload = { plans: [], total: 0 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getContentPlans()
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/content-plan?`, expect.any(Object))
    })

    it('appends limit when provided', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ plans: [], total: 0 }) })
      await getContentPlans({ limit: 50 })
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/content-plan?limit=50`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getContentPlans()).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getContentPlans()).rejects.toThrow('Failed to fetch content plans')
    })
  })

  describe('getContentPlanById', () => {
    it('returns plan on success', async () => {
      const payload = { id: 'p1', user_id: 'u1', niche_id: 1, period_days: 21, plan_json: '{}', created_at: '' }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getContentPlanById('p1')
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/content-plan/p1`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getContentPlanById('p1')).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getContentPlanById('p1')).rejects.toThrow('Failed to fetch content plan')
    })
  })

  describe('updateContentPlanProgress', () => {
    it('returns response on success', async () => {
      const payload = { progress: {} as any, completion_rate: 50 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await updateContentPlanProgress('p1', { step: 'day_1', status: 'completed' })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/content-plan/p1/progress`,
        expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ step: 'day_1', status: 'completed' }) })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(updateContentPlanProgress('p1', { step: 'day_1', status: 'completed' })).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(updateContentPlanProgress('p1', { step: 'day_1', status: 'completed' })).rejects.toThrow('Failed to update progress')
    })
  })

  describe('getContentPlanProgress', () => {
    it('returns progress on success', async () => {
      const payload = { progress: [], completion_rate: 0 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getContentPlanProgress('p1')
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/content-plan/p1/progress`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getContentPlanProgress('p1')).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getContentPlanProgress('p1')).rejects.toThrow('Failed to fetch progress')
    })
  })

  describe('deleteContentPlan', () => {
    it('succeeds when ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await deleteContentPlan('p1')
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/content-plan/p1`,
        expect.objectContaining({ method: 'DELETE' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(deleteContentPlan('p1')).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(deleteContentPlan('p1')).rejects.toThrow('Falha ao excluir plano')
    })
  })

  describe('generateDayVariation', () => {
    it('returns variation on success', async () => {
      const payload = { dayNumber: 1, newTitle: 'T', newHook: 'H', newScript: [], newCta: 'C' }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generateDayVariation('p1', 1)
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/content-plan/p1/days/1/variation`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generateDayVariation('p1', 1)).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(generateDayVariation('p1', 1)).rejects.toThrow('Falha ao gerar variação')
    })
  })
})
