/**
 * Tests for starter API (non-LLM): niches, content plans, recommendations, etc.
 */
import {
  getNiches,
  getNicheById,
  getSubnichesByNicheId,
  getVideoFormatsBySubnicheId,
  getNicheExampleChannels,
  getNicheRpmBenchmark,
  getNicheIntelligence,
  getSubnicheIntelligence,
  getLaunchRoadmap,
  updateLaunchRoadmapTask,
  getChannelConfigChecklist,
  saveLaunchStateNiche,
  resetLaunchState,
  listLaunches,
  createLaunch,
  setActiveLaunch,
  toggleOutlierFavorite,
  getValidationProgress,
  markAlertViewed,
  incrementValidationSearch,
  updateLaunch,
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
  updatePlanDay,
  generatePlanDayIdeas,
  generatePlanDayScripts,
  generateVideoScript,
  generateVideoTitles,
  generateVideoIdeas,
} from '@/lib/api/starter'
import { getStoredToken } from '@/lib/api/auth'

jest.mock('@/lib/api/config', () => ({ getApiBaseUrl: () => 'http://api.test' }))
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

  describe('getNicheExampleChannels', () => {
    it('returns channels on success', async () => {
      const payload = { niche: 'Tech', example_channels: ['c1', 'c2'] }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getNicheExampleChannels('Tech')
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(expect.stringContaining('niche=Tech'), expect.any(Object))
    })

    it('returns empty when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      const result = await getNicheExampleChannels('Tech')
      expect(result).toEqual({ niche: 'Tech', example_channels: [] })
    })

    it('returns empty when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      const result = await getNicheExampleChannels('Tech')
      expect(result).toEqual({ niche: 'Tech', example_channels: [] })
    })
  })

  describe('getNicheRpmBenchmark', () => {
    it('returns benchmark on success', async () => {
      const payload = { niche: 'Tech', rpm_usd: 5.5 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getNicheRpmBenchmark('Tech')
      expect(result).toEqual(payload)
    })

    it('returns null when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      const result = await getNicheRpmBenchmark('Tech')
      expect(result).toBeNull()
    })

    it('returns null when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      const result = await getNicheRpmBenchmark('Tech')
      expect(result).toBeNull()
    })

    it('returns null when rpm_usd <= 0', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ niche: 'Tech', rpm_usd: 0 }) })
      const result = await getNicheRpmBenchmark('Tech')
      expect(result).toBeNull()
    })
  })

  describe('getNicheIntelligence', () => {
    it('returns intelligence on success', async () => {
      const payload = { niche_id: 1, name: 'Tech', example_channels: [] }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getNicheIntelligence(1)
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/niche-intelligence/1`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getNicheIntelligence(1)).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getNicheIntelligence(1)).rejects.toThrow('Failed to fetch niche intelligence')
    })
  })

  describe('getSubnicheIntelligence', () => {
    it('returns intelligence on success', async () => {
      const payload = { niche_id: 1, name: 'Tech', example_channels: [] }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getSubnicheIntelligence(10)
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/subniche-intelligence/10`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getSubnicheIntelligence(10)).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('getLaunchRoadmap', () => {
    it('returns roadmap on success', async () => {
      const payload = { phases: [], can_generate_content_plan: true }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getLaunchRoadmap()
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/launch-roadmap`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getLaunchRoadmap()).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('updateLaunchRoadmapTask', () => {
    it('succeeds on ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await updateLaunchRoadmapTask({ task_id: 't1', status: 'completed' })
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/launch-roadmap`,
        expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ task_id: 't1', status: 'completed' }) })
      )
    })

    it('throws with detail when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, json: () => Promise.resolve({ detail: 'Task error' }) })
      await expect(updateLaunchRoadmapTask({ task_id: 't1', status: 'completed' })).rejects.toThrow('Task error')
    })

    it('throws generic when no detail', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, json: () => Promise.resolve({}) })
      await expect(updateLaunchRoadmapTask({ task_id: 't1', status: 'completed' })).rejects.toThrow('Falha ao atualizar')
    })
  })

  describe('getChannelConfigChecklist', () => {
    it('returns checklist on success', async () => {
      const payload = { items: [] }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getChannelConfigChecklist()
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/channel-config-checklist`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getChannelConfigChecklist()).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('saveLaunchStateNiche', () => {
    it('succeeds on ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await saveLaunchStateNiche(1, 2)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/launch-state`,
        expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ niche_id: 1, subniche_id: 2 }) })
      )
    })

    it('sends null for subniche when undefined', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await saveLaunchStateNiche(1)
      expect(fetch).toHaveBeenCalledWith(
        expect.any(String),
        expect.objectContaining({ body: JSON.stringify({ niche_id: 1, subniche_id: null }) })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(saveLaunchStateNiche(1)).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('resetLaunchState', () => {
    it('succeeds on ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await resetLaunchState()
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/launch-state/reset`, expect.objectContaining({ method: 'POST' }))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(resetLaunchState()).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('listLaunches', () => {
    it('returns launches on success', async () => {
      const payload = { launches: [], active_launch_id: null }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await listLaunches()
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/launches`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(listLaunches()).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('createLaunch', () => {
    it('returns launch on success', async () => {
      const payload = { id: 'l1', name: 'Meu lançamento', created_at: '', is_active: true, status: 'not_started', progress_percentage: 0 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await createLaunch('Novo')
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/launches`,
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ name: 'Novo' }) })
      )
    })

    it('uses default name when not provided', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({}) })
      await createLaunch()
      expect(fetch).toHaveBeenCalledWith(
        expect.any(String),
        expect.objectContaining({ body: JSON.stringify({ name: 'Meu lançamento' }) })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(createLaunch()).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('setActiveLaunch', () => {
    it('succeeds on ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await setActiveLaunch('l1')
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/launches/l1/active`,
        expect.objectContaining({ method: 'PATCH' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(setActiveLaunch('l1')).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('toggleOutlierFavorite', () => {
    it('returns is_favorited on success', async () => {
      const payload = { is_favorited: true }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await toggleOutlierFavorite('l1', 'v1')
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/launches/l1/outlier-favorites/v1`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(toggleOutlierFavorite('l1', 'v1')).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('getValidationProgress', () => {
    it('returns progress on success', async () => {
      const payload = { alert_viewed: true, searches_count: 3, favorites_count: 2 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getValidationProgress('l1')
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/starter/launches/l1/validation-progress`, expect.any(Object))
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(getValidationProgress('l1')).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('markAlertViewed', () => {
    it('succeeds on ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await markAlertViewed('l1')
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/launches/l1/validation-progress/alert-viewed`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(markAlertViewed('l1')).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('incrementValidationSearch', () => {
    it('returns searches_count on success', async () => {
      const payload = { searches_count: 4 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await incrementValidationSearch('l1')
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/launches/l1/validation-progress/increment-search`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(incrementValidationSearch('l1')).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('updateLaunch', () => {
    it('returns launch on success', async () => {
      const payload = { id: 'l1', name: 'Updated', created_at: '', is_active: true, status: 'in_progress', progress_percentage: 50 }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await updateLaunch('l1', { name: 'Updated', niche_id: 2 })
      expect(result).toEqual(payload)
      const body = JSON.parse((fetch as jest.Mock).mock.calls[0][1].body)
      expect(body).toEqual({ name: 'Updated', niche_id: 2 })
    })

    it('sends only defined fields', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({}) })
      await updateLaunch('l1', { subniche_id: 5 })
      const body = JSON.parse((fetch as jest.Mock).mock.calls[0][1].body)
      expect(body).toEqual({ subniche_id: 5 })
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(updateLaunch('l1', {})).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('updatePlanDay', () => {
    it('returns day data on success', async () => {
      const payload = { day: 9, ideas: [], videos: [] }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await updatePlanDay('p1', 9, { ideas: [] })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/content-plan/p1/days/9`,
        expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ ideas: [] }) })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(updatePlanDay('p1', 9, {})).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('generatePlanDayIdeas', () => {
    it('returns ideas on success', async () => {
      const payload = { ideas: [], metadata: {} }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generatePlanDayIdeas('p1', 9)
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/content-plan/p1/days/9/generate-ideas`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generatePlanDayIdeas('p1', 9)).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('generatePlanDayScripts', () => {
    it('returns videos on success', async () => {
      const payload = { videos: [] }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generatePlanDayScripts('p1', 9)
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/starter/content-plan/p1/days/9/generate-scripts`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws with detail when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, json: () => Promise.resolve({ detail: 'Script error' }) })
      await expect(generatePlanDayScripts('p1', 9)).rejects.toThrow('Script error')
    })

    it('throws generic when no detail', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, json: () => Promise.reject(new Error('parse')) })
      await expect(generatePlanDayScripts('p1', 9)).rejects.toThrow('Falha ao gerar roteiros do dia')
    })
  })

  describe('generateVideoScript', () => {
    it('returns script on success', async () => {
      const payload = { script: 'Hello', metadata: { niche: 'Tech', subniche: 'AI', duration_minutes: 10, style: 'casual', provider: 'openai', model: 'gpt', tokens_used: 100, cost_usd: '0.01' } }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generateVideoScript({ niche: 'Tech', subniche: 'AI', duration_minutes: 10, style: 'casual' })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/llm/generate-script`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generateVideoScript({ niche: 'T', subniche: 'S', duration_minutes: 5, style: 's' })).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('generateVideoTitles', () => {
    it('returns titles on success', async () => {
      const payload = { titles: ['T1'], metadata: { topic: 'x', niche: 'Tech', count_requested: 1, provider: 'o', model: 'm', tokens_used: 10, cost_usd: '0' } }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generateVideoTitles({ topic: 'x', niche: 'Tech' })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/llm/generate-titles`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generateVideoTitles({ topic: 'x', niche: 'T' })).rejects.toThrow('Usuário não autenticado')
    })
  })

  describe('generateVideoIdeas', () => {
    it('returns ideas on success', async () => {
      const payload = { ideas: [], metadata: { niche: 'T', subniche: 'S', content_type: 'short', count_requested: 3, provider: 'o', model: 'm', tokens_used: 10, cost_usd: '0' } }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await generateVideoIdeas({ niche: 'T', subniche: 'S', content_type: 'short' })
      expect(result).toEqual(payload)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/llm/generate-ideas`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(generateVideoIdeas({ niche: 'T', subniche: 'S', content_type: 'short' })).rejects.toThrow('Usuário não autenticado')
    })
  })
})
