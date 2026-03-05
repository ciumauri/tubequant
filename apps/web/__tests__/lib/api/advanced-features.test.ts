/**
 * Tests for advanced-features API
 */
import {
  getEarningsEstimate,
  getCPMBenchmarksRaw,
  flattenBenchmarksToCPMList,
  getCPMBenchmarks,
  getDataSourceConfig,
  updateDataSourceConfig,
  testDataSource,
  getTopChannels,
  getBulkEarningsEstimates,
  getChannelEarningsComparison,
  getGrowthProjection,
  getChannelComparison,
  getInfrastructureHealth,
  getProxyStatus,
  testProxies,
  getTimescaleDBStatus,
  setupTimescaleDB,
  getChannelTrends,
  getVideoPerformance,
  type ApiBenchmarksResponse,
} from '@/lib/api/advanced-features'

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: jest.fn(() => 'http://api.test'),
}))

const mockFetch = jest.fn()
const originalFetch = global.fetch

describe('advanced-features API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    global.fetch = mockFetch
    Object.defineProperty(global, 'localStorage', {
      value: { getItem: jest.fn(() => 'token') },
      writable: true,
    })
  })

  afterEach(() => {
    global.fetch = originalFetch
  })

  describe('getEarningsEstimate', () => {
    it('returns estimate on success', async () => {
      const payload = {
        channel_id: 'UC123',
        period_days: 30,
        estimated_monthly_views: 1e6,
        cpm: { min: 1, max: 10, avg: 5 },
        earnings_monthly: { min_usd: 100, max_usd: 1000, avg_usd: 500 },
        earnings_annual: { min_usd: 1200, max_usd: 12000, avg_usd: 6000 },
        confidence: 'medium',
      }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getEarningsEstimate('UC123', undefined, 30)
      expect(result).toEqual(payload)
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/earnings/estimate'),
        expect.any(Object)
      )
    })

    it('throws on error response', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false, text: () => Promise.resolve('Server error') })
      await expect(getEarningsEstimate('UC123')).rejects.toThrow('Server error')
    })
  })

  describe('getCPMBenchmarksRaw', () => {
    it('returns benchmarks on success', async () => {
      const payload: ApiBenchmarksResponse = {
        benchmarks: {
          Tech: {
            countries: [{ country: 'US', cpm_avg: 5 }],
            cpm_min: 2,
            cpm_max: 10,
            cpm_global_avg: 5,
          },
        },
      }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getCPMBenchmarksRaw()
      expect(result).toEqual(payload)
    })

    it('returns empty benchmarks when response not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false, text: () => Promise.resolve('') })
      const result = await getCPMBenchmarksRaw()
      expect(result).toMatchObject({ benchmarks: {} })
      expect(result.generated_at).toBeDefined()
    })
  })

  describe('flattenBenchmarksToCPMList', () => {
    it('flattens niche with countries', () => {
      const res: ApiBenchmarksResponse = {
        benchmarks: {
          Tech: {
            countries: [{ country: 'us', cpm_avg: 5 }, { country: 'BR', cpm_avg: 3 }],
            cpm_min: 1,
            cpm_max: 10,
            cpm_global_avg: 5,
          },
        },
      }
      const list = flattenBenchmarksToCPMList(res)
      expect(list).toHaveLength(2)
      expect(list[0]).toMatchObject({ niche: 'Tech', country_code: 'US', cpm_avg: 5, cpm_min: 1, cpm_max: 10 })
      expect(list[1]).toMatchObject({ niche: 'Tech', country_code: 'BR', cpm_avg: 3 })
    })

    it('uses single row with cpm_global_avg when no countries', () => {
      const res: ApiBenchmarksResponse = {
        benchmarks: {
          Gaming: {
            countries: [],
            cpm_min: 2,
            cpm_max: 8,
            cpm_global_avg: 5,
          },
        },
      }
      const list = flattenBenchmarksToCPMList(res)
      expect(list).toHaveLength(1)
      expect(list[0]).toMatchObject({ niche: 'Gaming', country_code: 'US', cpm_avg: 5, cpm_min: 2, cpm_max: 8 })
    })

    it('uses average of cpm_min and cpm_max when no cpm_global_avg and no countries', () => {
      const res: ApiBenchmarksResponse = {
        benchmarks: {
          News: {
            countries: [],
            cpm_min: 2,
            cpm_max: 10,
          },
        },
      }
      const list = flattenBenchmarksToCPMList(res)
      expect(list).toHaveLength(1)
      expect(list[0].cpm_avg).toBe(6)
    })

    it('handles empty benchmarks', () => {
      const list = flattenBenchmarksToCPMList({ benchmarks: {} })
      expect(list).toEqual([])
    })

    it('handles undefined benchmarks', () => {
      const list = flattenBenchmarksToCPMList({ benchmarks: undefined as any })
      expect(list).toEqual([])
    })
  })

  describe('getCPMBenchmarks', () => {
    it('filters by niche and country when provided', async () => {
      const res: ApiBenchmarksResponse = {
        benchmarks: {
          Tech: {
            countries: [{ country: 'US', cpm_avg: 5 }, { country: 'BR', cpm_avg: 3 }],
            cpm_min: 1,
            cpm_max: 10,
          },
        },
      }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(res) })
      const list = await getCPMBenchmarks('tech', 'US')
      expect(list).toHaveLength(1)
      expect(list[0].niche).toBe('Tech')
      expect(list[0].country_code).toBe('US')
    })
  })

  describe('getDataSourceConfig', () => {
    it('returns config on success', async () => {
      const config = { youtube_api: { enabled: true }, ytdlp: { enabled: false }, playwright: { enabled: false } }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(config) })
      const result = await getDataSourceConfig()
      expect(result).toEqual(config)
    })

    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(getDataSourceConfig()).rejects.toThrow('Failed to fetch data source config')
    })
  })

  describe('updateDataSourceConfig', () => {
    it('returns updated config on success', async () => {
      const config = { youtube_api: { enabled: false } }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(config) })
      const result = await updateDataSourceConfig(config)
      expect(result).toEqual(config)
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/hybrid-data/config'),
        expect.objectContaining({ method: 'PUT', body: JSON.stringify(config) })
      )
    })

    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(updateDataSourceConfig({})).rejects.toThrow('Failed to update data source config')
    })
  })

  describe('testDataSource', () => {
    it('returns status for source', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ status: 'ok', message: 'OK' }) })
      const result = await testDataSource('youtube_api')
      expect(result).toEqual({ status: 'ok', message: 'OK' })
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/hybrid-data/test/youtube_api'),
        expect.any(Object)
      )
    })

    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(testDataSource('playwright')).rejects.toThrow('Failed to test data source')
    })
  })

  describe('getTopChannels', () => {
    it('returns top channels on success', async () => {
      const payload = [{ channel: { id: 'UC1' }, earnings: {} }]
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getTopChannels(5)
      expect(result).toEqual(payload)
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('limit=5'), expect.any(Object))
    })
  })

  describe('getBulkEarningsEstimates', () => {
    it('returns bulk estimates on success', async () => {
      const payload = [{ channel_id: 'UC1', earnings: {} }]
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getBulkEarningsEstimates(['UC1'])
      expect(result).toEqual(payload)
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/earnings/bulk-estimate'),
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ channel_ids: ['UC1'] }) })
      )
    })
  })

  describe('getChannelEarningsComparison', () => {
    it('returns comparison on success', async () => {
      const payload = { channel1_id: 'UC1', channel2_id: 'UC2', comparison: {} }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getChannelEarningsComparison('UC1', 'UC2')
      expect(result).toEqual(payload)
    })
  })

  describe('getGrowthProjection', () => {
    it('returns projection on success', async () => {
      const payload = { channel_id: 'UC1', projections: [] }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getGrowthProjection('UC1', 100000)
      expect(result).toEqual(payload)
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('target_subscribers=100000'),
        expect.any(Object)
      )
    })
  })

  describe('getChannelComparison', () => {
    it('returns channel comparison on success', async () => {
      const payload = { channel1: {}, channel2: {}, comparison: {} }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getChannelComparison('UC1', 'UC2', 30)
      expect(result).toEqual(payload)
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('period_days=30'),
        expect.any(Object)
      )
    })
  })

  describe('getInfrastructureHealth', () => {
    it('returns health on success', async () => {
      const payload = { status: 'ok', timescaledb: {}, proxy: {} }
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) })
      const result = await getInfrastructureHealth()
      expect(result).toEqual(payload)
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/infrastructure/health'),
        expect.any(Object)
      )
    })
  })

  describe('getProxyStatus', () => {
    it('returns status on success', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ enabled: true }) })
      const result = await getProxyStatus()
      expect(result).toEqual({ enabled: true })
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('/api/infrastructure/proxy/status'), expect.any(Object))
    })
    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(getProxyStatus()).rejects.toThrow('Failed to fetch proxy status')
    })
  })

  describe('testProxies', () => {
    it('returns results on success', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ status: 'ok', results: [] }) })
      const result = await testProxies()
      expect(result).toEqual({ status: 'ok', results: [] })
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('/api/infrastructure/proxy/test'), expect.objectContaining({ method: 'POST' }))
    })
    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(testProxies()).rejects.toThrow('Failed to test proxies')
    })
  })

  describe('getTimescaleDBStatus', () => {
    it('returns status on success', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ connected: true }) })
      const result = await getTimescaleDBStatus()
      expect(result).toEqual({ connected: true })
    })
    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(getTimescaleDBStatus()).rejects.toThrow('Failed to fetch TimescaleDB status')
    })
  })

  describe('setupTimescaleDB', () => {
    it('returns status on success', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ status: 'ok' }) })
      const result = await setupTimescaleDB()
      expect(result).toEqual({ status: 'ok' })
    })
    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(setupTimescaleDB()).rejects.toThrow('Failed to setup TimescaleDB')
    })
  })

  describe('getChannelTrends', () => {
    it('returns trends on success', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ trends: [] }) })
      const result = await getChannelTrends('UC123', 7)
      expect(result).toEqual({ trends: [] })
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('days=7'), expect.any(Object))
    })
    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(getChannelTrends('UC123')).rejects.toThrow('Failed to fetch channel trends')
    })
  })

  describe('getVideoPerformance', () => {
    it('returns performance on success', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ views: 1000 }) })
      const result = await getVideoPerformance('vid123')
      expect(result).toEqual({ views: 1000 })
    })
    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false })
      await expect(getVideoPerformance('vid123')).rejects.toThrow('Failed to fetch video performance')
    })
  })
})
