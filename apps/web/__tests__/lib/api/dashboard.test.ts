/**
 * Tests for dashboard API functions
 */
import {
  getDashboardSummary,
  refreshDashboard,
  getOutliers,
  DashboardSummary,
  OutlierVideoItem,
  RefreshResult,
} from '@/lib/api/dashboard'
import { getStoredToken } from '@/lib/api/auth'

// Mock fetch
global.fetch = jest.fn()

// Mock auth module
jest.mock('@/lib/api/auth')
const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>

describe('dashboard API', () => {
  const mockSummary: DashboardSummary = {
    total_videos: 1000,
    avg_vph: 2500,
    total_outliers: 25,
    total_channels: 50,
  }

  const mockOutlier: OutlierVideoItem = {
    id: 'video123',
    title: 'Test Video',
    channel_id: 'channel123',
    channel_title: 'Test Channel',
    last_vph: 5000,
    total_views: 100000,
    thumbnail_url: 'https://example.com/thumb.jpg',
    published_at: '2024-01-01T00:00:00Z',
  }

  const mockRefreshResult: RefreshResult = {
    channels_processed: 10,
    videos_updated: 100,
    metrics_added: 500,
    outliers_set: 5,
    errors: [],
  }

  beforeEach(() => {
    jest.clearAllMocks()
    mockGetStoredToken.mockReturnValue('test-token')
  })

  describe('getDashboardSummary', () => {
    it('successfully gets dashboard summary', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockSummary),
      })

      const result = await getDashboardSummary()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/summary'),
        {
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
        }
      )
      expect(result).toEqual(mockSummary)
    })

    it('handles dashboard summary error with detail message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Unauthorized access' }),
      })

      await expect(getDashboardSummary()).rejects.toThrow('Unauthorized access')
    })

    it('handles dashboard summary error with generic message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.reject(new Error('Network error')),
      })

      await expect(getDashboardSummary()).rejects.toThrow('Erro ao carregar resumo')
    })

    it('works without token', async () => {
      mockGetStoredToken.mockReturnValue(null)

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockSummary),
      })

      await getDashboardSummary()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/summary'),
        {
          headers: {
            'Content-Type': 'application/json',
          },
        }
      )
    })
  })

  describe('refreshDashboard', () => {
    it('successfully refreshes dashboard', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockRefreshResult),
      })

      const result = await refreshDashboard()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/refresh'),
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
        }
      )
      expect(result).toEqual(mockRefreshResult)
    })

    it('handles refresh dashboard error with detail message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Refresh failed' }),
      })

      await expect(refreshDashboard()).rejects.toThrow('Refresh failed')
    })

    it('handles refresh dashboard error with generic message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.reject(new Error('Network error')),
      })

      await expect(refreshDashboard()).rejects.toThrow('Erro ao atualizar dados')
    })

    it('works without token', async () => {
      mockGetStoredToken.mockReturnValue(null)

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockRefreshResult),
      })

      await refreshDashboard()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/refresh'),
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
        }
      )
    })
  })

  describe('getOutliers', () => {
    it('successfully gets outliers', async () => {
      const mockOutliers = [mockOutlier]

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockOutliers),
      })

      const result = await getOutliers()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/outliers'),
        {
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
        }
      )
      expect(result).toEqual(mockOutliers)
    })

    it('handles get outliers error with detail message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Failed to load outliers' }),
      })

      await expect(getOutliers()).rejects.toThrow('Failed to load outliers')
    })

    it('handles get outliers error with generic message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.reject(new Error('Network error')),
      })

      await expect(getOutliers()).rejects.toThrow('Erro ao carregar outliers')
    })

    it('works without token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      const mockOutliers = [mockOutlier]

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockOutliers),
      })

      await getOutliers()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/outliers'),
        {
          headers: {
            'Content-Type': 'application/json',
          },
        }
      )
    })

    it('handles empty outliers array', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([]),
      })

      const result = await getOutliers()

      expect(result).toEqual([])
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/outliers'),
        expect.any(Object)
      )
    })
  })
})
