/**
 * Tests for dashboard API functions
 */
import {
  getDashboardSummary,
  refreshDashboard,
  getOutliers,
  getOutlierTitles,
  exportOutliersToCSV,
  exportOutlierTitlesToCSV,
  getInsights,
  getGrowthTimeline,
  getChannelComparison,
  searchVideosLive,
  DashboardSummary,
  OutlierVideoItem,
  OutlierTitleItem,
  RefreshResult,
  InsightsData,
  TimelineData,
  ChannelComparisonData,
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
        status: 500,
        json: () => Promise.resolve({ detail: 'Failed to load outliers' }),
      })

      await expect(getOutliers()).rejects.toThrow('Failed to load outliers')
    })

    it('throws ApiAuthError on 401 / token inválido', async () => {
      const { ApiAuthError } = await import('@/lib/api/dashboard')
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: () => Promise.resolve({ detail: 'Token inválido ou expirado' }),
      })

      await expect(getOutliers()).rejects.toThrow(ApiAuthError)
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

    it('passes filters as query string', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([]),
      })

      await getOutliers({
        channel_id: 'UC123',
        min_vph: 1000,
        max_vph: 50000,
        is_short: true,
        date_from: '2024-01-01',
        date_to: '2024-01-31',
        search: 'tutorial',
        sort_by: 'last_vph',
        sort_order: 'desc',
        limit: 100,
      })

      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('channel_id=UC123')
      expect(url).toContain('min_vph=1000')
      expect(url).toContain('max_vph=50000')
      expect(url).toContain('is_short=true')
      expect(url).toContain('date_from=2024-01-01')
      expect(url).toContain('date_to=2024-01-31')
      expect(url).toContain('search=tutorial')
      expect(url).toContain('sort_by=last_vph')
      expect(url).toContain('sort_order=desc')
      expect(url).toContain('limit=100')
    })
  })

  describe('getOutlierTitles', () => {
    const mockTitle: OutlierTitleItem = {
      id: 'title1',
      title: 'Video Title',
      channel_title: 'Channel',
      last_vph: 3000,
      total_views: 50000,
      published_at: '2024-01-01',
      is_short: false,
    }

    it('successfully gets outlier titles', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([mockTitle]),
      })

      const result = await getOutlierTitles()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/outliers/titles'),
        expect.any(Object)
      )
      expect(result).toEqual([mockTitle])
    })

    it('passes filters and handles error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Erro títulos' }),
      })

      await expect(getOutlierTitles({ limit: 50 })).rejects.toThrow('Erro títulos')
      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('limit=50')
    })
  })

  describe('getInsights', () => {
    const mockInsights: InsightsData = {
      total_channels: 10,
      total_videos: 100,
      total_outliers: 5,
      avg_vph: 2000,
      top_performing_channel: { id: 'UC1', title: 'Top', avg_vph: 5000 },
      fastest_growing_channel: {
        id: 'UC2',
        title: 'Fast',
        views_gained_7d: 10000,
        subs_gained_7d: 500,
      },
      content_distribution: { shorts: 30, longs: 70, shorts_percentage: 30 },
      category_breakdown: [],
      performance_trends: { improving: 3, stable: 5, declining: 2 },
    }

    it('successfully gets insights', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockInsights),
      })

      const result = await getInsights()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/insights'),
        expect.any(Object)
      )
      expect(result).toEqual(mockInsights)
    })

    it('handles error with detail', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Insights error' }),
      })

      await expect(getInsights()).rejects.toThrow('Insights error')
    })
  })

  describe('getGrowthTimeline', () => {
    const mockTimeline: TimelineData[] = [
      { date: '2024-01-01', total_views: 1000, total_subscribers: 100 },
    ]

    it('successfully gets timeline', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockTimeline),
      })

      const result = await getGrowthTimeline(30)

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/timeline'),
        expect.any(Object)
      )
      expect((fetch as jest.Mock).mock.calls[0][0]).toContain('days=30')
      expect(result).toEqual(mockTimeline)
    })

    it('handles error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.reject(new Error('net')),
      })

      await expect(getGrowthTimeline()).rejects.toThrow('Erro ao carregar timeline')
    })
  })

  describe('getChannelComparison', () => {
    const mockComparison: ChannelComparisonData[] = [
      {
        id: 'UC1',
        title: 'Canal 1',
        thumbnail_url: null,
        total_videos: 50,
        total_views: 100000,
        avg_vph: 2000,
        outliers_count: 5,
        views_gained_7d: 1000,
        subs_gained_7d: 50,
        last_updated: '2024-01-01',
      },
    ]

    it('successfully gets channel comparison', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockComparison),
      })

      const result = await getChannelComparison()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/channel-comparison'),
        expect.any(Object)
      )
      expect(result).toEqual(mockComparison)
    })

    it('handles error with detail', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Comparison error' }),
      })

      await expect(getChannelComparison()).rejects.toThrow('Comparison error')
    })
  })

  describe('searchVideosLive', () => {
    const mockSearchResponse = {
      videos: [
        {
          video_id: 'abc123',
          title: 'Test Video',
          view_count_text: '1K views',
          channel_title: 'Channel',
          thumbnail_url: null,
          source: 'test',
          country: 'BR',
          scraped_at: null,
          magic_score: 75,
          is_outlier: false,
          is_favorited: false,
          view_count: 1000,
          is_short: false,
        },
      ],
      next_token: null,
    }

    it('successfully searches videos', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockSearchResponse),
      })

      const result = await searchVideosLive('investir')

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/search-videos-live'),
        expect.objectContaining({
          headers: expect.any(Object),
        })
      )
      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('q=investir')
      expect(url).toContain('limit=50')
      expect(result).toEqual(mockSearchResponse)
    })

    it('passes filters as query params', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockSearchResponse),
      })

      await searchVideosLive('keyword', {
        country: 'US',
        limit: 20,
        launch_id: 'launch-1',
        continuation: 'token123',
        search_type: 'videos',
        min_views: 10000,
        max_views: 1000000,
      })

      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('q=keyword')
      expect(url).toContain('country=US')
      expect(url).toContain('limit=20')
      expect(url).toContain('launch_id=launch-1')
      expect(url).toContain('continuation=token123')
      expect(url).toContain('search_type=videos')
      expect(url).toContain('min_views=10000')
      expect(url).toContain('max_views=1000000')
    })

    it('throws on not ok response', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
      })

      await expect(searchVideosLive('test')).rejects.toThrow('Erro ao buscar vídeos')
    })
  })

  describe('exportOutliersToCSV', () => {
    const createMockResponse = (filename?: string) => {
      const blob = new Blob(['csv,data'])
      return {
        ok: true,
        blob: () => Promise.resolve(blob),
        headers: {
          get: jest.fn((h: string) =>
            h === 'Content-Disposition' && filename
              ? `attachment; filename="${filename}"`
              : null
          ),
        },
      }
    }

    beforeEach(() => {
      const link = { href: '', download: '', click: jest.fn() }
      jest.spyOn(document, 'createElement').mockImplementation((tag: string) => {
        if (tag === 'a') return link as unknown as HTMLAnchorElement
        return document.createElement(tag)
      })
      jest.spyOn(document.body, 'appendChild').mockImplementation(() => null as unknown as Node)
      jest.spyOn(document.body, 'removeChild').mockImplementation(() => null as unknown as Node)
      window.URL.createObjectURL = jest.fn(() => 'blob:mock')
      window.URL.revokeObjectURL = jest.fn()
    })

    it('downloads CSV with optional filename from header', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce(createMockResponse('outliers-2024.csv'))

      await exportOutliersToCSV()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/outliers/export/csv'),
        expect.any(Object)
      )
      expect(window.URL.createObjectURL).toHaveBeenCalled()
      expect(window.URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock')
    })

    it('uses default filename when no Content-Disposition', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        blob: () => Promise.resolve(new Blob()),
        headers: { get: () => null },
      })

      await exportOutliersToCSV({ channel_id: 'UC123' })

      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('channel_id=UC123')
    })

    it('throws on not ok response', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Export failed' }),
      })

      await expect(exportOutliersToCSV()).rejects.toThrow('Export failed')
    })
  })

  describe('exportOutlierTitlesToCSV', () => {
    beforeEach(() => {
      const link = { href: '', download: '', click: jest.fn() }
      jest.spyOn(document, 'createElement').mockImplementation((tag: string) => {
        if (tag === 'a') return link as unknown as HTMLAnchorElement
        return document.createElement(tag)
      })
      jest.spyOn(document.body, 'appendChild').mockImplementation(() => null as unknown as Node)
      jest.spyOn(document.body, 'removeChild').mockImplementation(() => null as unknown as Node)
      window.URL.createObjectURL = jest.fn(() => 'blob:mock')
      window.URL.revokeObjectURL = jest.fn()
    })

    it('downloads titles CSV', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        blob: () => Promise.resolve(new Blob()),
        headers: { get: () => null },
      })

      await exportOutlierTitlesToCSV()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/outliers/titles/export/csv'),
        expect.any(Object)
      )
    })

    it('throws on not ok response', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Export titles failed' }),
      })

      await expect(exportOutlierTitlesToCSV()).rejects.toThrow('Export titles failed')
    })
  })
})
