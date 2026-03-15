/**
 * Tests for hybrid-config API
 */
import {
  getHybridConfig,
  saveHybridConfig,
  testDataSource,
  getSourcesStatus,
  type HybridConfig,
} from '@/lib/api/hybrid-config'

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: jest.fn(() => 'http://api.test'),
  getAuthHeaders: jest.fn(() => ({ 'Content-Type': 'application/json', Authorization: 'Bearer token' })),
}))

const BASE = 'http://api.test'

describe('hybrid-config API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    const { getApiBaseUrl } = require('@/lib/api/config')
    getApiBaseUrl.mockReturnValue(BASE)
    global.fetch = jest.fn()
  })

  const mockConfig: HybridConfig = {
    youtube_api: { enabled: true, api_key: 'key', quota_limit: 10000, priority: 1 },
    ytdlp: { enabled: true, use_proxy: false, priority: 2 },
    playwright: { enabled: false, use_proxy: false, priority: 3 },
    suno_api: { enabled: false },
  }

  describe('getHybridConfig', () => {
    it('returns config on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockConfig),
      })
      const result = await getHybridConfig()
      expect(result).toEqual(mockConfig)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/hybrid-config/config`, expect.objectContaining({ headers: expect.any(Object) }))
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getHybridConfig()).rejects.toThrow('Erro ao carregar configuração')
    })
  })

  describe('saveHybridConfig', () => {
    it('returns success on 200', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ success: true, message: 'OK' }),
      })
      const result = await saveHybridConfig(mockConfig)
      expect(result).toEqual({ success: true, message: 'OK' })
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/hybrid-config/config`,
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify(mockConfig),
        })
      )
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(saveHybridConfig(mockConfig)).rejects.toThrow('Erro ao salvar configuração')
    })
  })

  describe('testDataSource', () => {
    it('returns status for youtube_api', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ status: 'success', message: '' }),
      })
      const result = await testDataSource('youtube_api')
      expect(result).toEqual({ status: 'success', message: '' })
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/hybrid-config/test/youtube_api`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(testDataSource('ytdlp')).rejects.toThrow('Erro ao testar ytdlp')
    })
  })

  describe('getSourcesStatus', () => {
    it('returns status on success', async () => {
      const status = {
        youtube_api: { status: 'active', message: '' },
        ytdlp: { status: 'disabled', message: '' },
        playwright: { status: 'error', message: 'Not installed' },
      }
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(status) })
      const result = await getSourcesStatus()
      expect(result).toEqual(status)
      expect(fetch).toHaveBeenCalledWith(`${BASE}/api/hybrid-config/status`, expect.any(Object))
    })

    it('throws when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getSourcesStatus()).rejects.toThrow('Erro ao carregar status das fontes')
    })
  })
})
