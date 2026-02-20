/**
 * Tests for niches API functions
 */
import {
  getNichesExplore,
  SUGGESTED_CATEGORIES,
  NicheItem,
  NicheExploreResponse,
} from '@/lib/api/niches'
import { getStoredToken } from '@/lib/api/auth'

// Mock fetch
global.fetch = jest.fn()

// Mock auth module
jest.mock('@/lib/api/auth')
const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>

describe('niches API', () => {
  const mockNiche: NicheItem = {
    id: 'tecnologia',
    name: 'Tecnologia',
    category: 'Tecnologia',
    avg_vph: 2500,
    total_channels: 1500,
    total_videos: '50000',
    growth: 5.2,
    saturation: 'low',
    trend: [100, 120, 110, 130, 140],
    trend_color_var: 'success',
    hot: true,
  }

  const mockNichesResponse: NicheExploreResponse = {
    niches: [mockNiche],
    total_hot: 1,
    total_monitored: 50,
    max_growth: 5.2,
  }

  beforeEach(() => {
    jest.clearAllMocks()
    mockGetStoredToken.mockReturnValue('test-token')
    // getAuthHeaders() in config reads from localStorage, not getStoredToken
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem('access_token', 'test-token')
    }
  })

  describe('SUGGESTED_CATEGORIES', () => {
    it('contains expected categories', () => {
      expect(SUGGESTED_CATEGORIES).toContain('Tecnologia')
      expect(SUGGESTED_CATEGORIES).toContain('Finanças')
      expect(SUGGESTED_CATEGORIES).toContain('Gaming')
      expect(SUGGESTED_CATEGORIES).toContain('Saúde')
      expect(SUGGESTED_CATEGORIES).toContain('Educação')
      expect(SUGGESTED_CATEGORIES).toContain('Culinária')
      expect(SUGGESTED_CATEGORIES).toContain('IA Generativa')
      expect(SUGGESTED_CATEGORIES).toContain('Renda Extra Online')
    })

    it('has correct length', () => {
      expect(SUGGESTED_CATEGORIES).toHaveLength(8)
    })

    it('contains only strings', () => {
      SUGGESTED_CATEGORIES.forEach(category => {
        expect(typeof category).toBe('string')
      })
    })
  })

  describe('getNichesExplore', () => {
    it('successfully gets niches explore data', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockNichesResponse),
      })

      const result = await getNichesExplore()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/niches/explore'),
        {
          method: 'GET',
          headers: expect.objectContaining({
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          }),
        }
      )
      expect(result).toEqual(mockNichesResponse)
    })

    it('handles niches explore error with detail message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Failed to load niches' }),
      })

      await expect(getNichesExplore()).rejects.toThrow('Failed to load niches')
    })

    it('handles niches explore error with generic message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.reject(new Error('Network error')),
      })

      await expect(getNichesExplore()).rejects.toThrow('Erro ao carregar nichos')
    })

    it('works without token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      if (typeof localStorage !== 'undefined') {
        localStorage.removeItem('access_token')
      }

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockNichesResponse),
      })

      await getNichesExplore()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/niches/explore'),
        {
          method: 'GET',
          headers: expect.objectContaining({
            'Content-Type': 'application/json',
          }),
        }
      )
    })

    it('handles empty niches array', async () => {
      const emptyResponse: NicheExploreResponse = {
        niches: [],
        total_hot: 0,
        total_monitored: 0,
        max_growth: 0,
      }

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(emptyResponse),
      })

      const result = await getNichesExplore()

      expect(result).toEqual(emptyResponse)
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/niches/explore'),
        expect.objectContaining({
          method: 'GET',
          headers: expect.any(Object),
        })
      )
    })

    it('handles multiple niches', async () => {
      const multipleNichesResponse: NicheExploreResponse = {
        niches: [
          mockNiche,
          {
            id: 'financas',
            name: 'Finanças',
            category: 'Finanças',
            avg_vph: 4000,
            total_channels: 800,
            total_videos: '25000',
            growth: 3.1,
            saturation: 'medium',
            trend: [80, 85, 90, 88, 92],
            trend_color_var: 'warning',
            hot: false,
          },
        ],
        total_hot: 1,
        total_monitored: 100,
        max_growth: 5.2,
      }

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(multipleNichesResponse),
      })

      const result = await getNichesExplore()

      expect(result).toEqual(multipleNichesResponse)
      expect(result.niches).toHaveLength(2)
    })

    it('handles all saturation levels', async () => {
      const saturationLevelsResponse: NicheExploreResponse = {
        niches: [
          { ...mockNiche, id: 'low', saturation: 'low' as const },
          { ...mockNiche, id: 'medium', saturation: 'medium' as const },
          { ...mockNiche, id: 'high', saturation: 'high' as const },
        ],
        total_hot: 0,
        total_monitored: 30,
        max_growth: 2.5,
      }

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(saturationLevelsResponse),
      })

      const result = await getNichesExplore()

      expect(result.niches.map(n => n.saturation)).toEqual(['low', 'medium', 'high'])
    })

    it('handles all trend color variants', async () => {
      const trendColorsResponse: NicheExploreResponse = {
        niches: [
          { ...mockNiche, id: 'success', trend_color_var: 'success' as const },
          { ...mockNiche, id: 'warning', trend_color_var: 'warning' as const },
          { ...mockNiche, id: 'destructive', trend_color_var: 'destructive' as const },
          { ...mockNiche, id: 'info', trend_color_var: 'info' as const },
        ],
        total_hot: 2,
        total_monitored: 40,
        max_growth: 4.0,
      }

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(trendColorsResponse),
      })

      const result = await getNichesExplore()

      expect(result.niches.map(n => n.trend_color_var)).toEqual([
        'success', 'warning', 'destructive', 'info'
      ])
    })
  })
})
