/**
 * Tests for admin scrapers API
 */
import {
  getScrapersStatus,
  getScraperRuns,
  updateScraperInterval,
  toggleScraper,
  runScraperNow,
  type ScraperStatusItem,
  type ScraperRunItem,
  type ScraperExecutionResult,
} from '@/lib/api/admin-scrapers'
import { getApiBaseUrl } from '@/lib/api/config'
import { getStoredToken } from '@/lib/api/auth'

jest.mock('@/lib/api/config')
jest.mock('@/lib/api/auth')

const mockGetApiBaseUrl = getApiBaseUrl as jest.MockedFunction<typeof getApiBaseUrl>
const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>

const BASE = 'http://api.test'

describe('admin-scrapers API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetApiBaseUrl.mockReturnValue(BASE)
    mockGetStoredToken.mockReturnValue('admin-token')
    global.fetch = jest.fn()
  })

  describe('getScrapersStatus', () => {
    const mockStatus: ScraperStatusItem[] = [
      {
        name: 'youtube_trending',
        interval_days: 1,
        last_run_at: '2024-01-15T10:00:00Z',
        enabled: true,
        next_run_at: '2024-01-16T10:00:00Z',
      },
    ]

    it('returns status list on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockStatus),
      })
      const result = await getScrapersStatus()
      expect(result).toEqual(mockStatus)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/admin/scrapers/status`,
        expect.objectContaining({ headers: expect.objectContaining({ Authorization: 'Bearer admin-token' }) })
      )
    })

    it('throws on 403', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, status: 403 })
      await expect(getScrapersStatus()).rejects.toThrow('Acesso restrito a administradores')
    })

    it('throws on other error', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, status: 500 })
      await expect(getScrapersStatus()).rejects.toThrow('Erro ao carregar status')
    })
  })

  describe('getScraperRuns', () => {
    const mockRuns: ScraperRunItem[] = [
      {
        id: 1,
        scraper_name: 'yt',
        status: 'success',
        started_at: '2024-01-15T10:00:00Z',
        finished_at: '2024-01-15T10:05:00Z',
        duration_sec: 300,
        items_collected: 50,
        error_message: null,
      },
    ]

    it('returns runs on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockRuns),
      })
      const result = await getScraperRuns('youtube_trending')
      expect(result).toEqual(mockRuns)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/admin/scrapers/youtube_trending/runs?limit=20`,
        expect.any(Object)
      )
    })

    it('uses custom limit', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve([]) })
      await getScraperRuns('my_scraper', 5)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/admin/scrapers/my_scraper/runs?limit=5`,
        expect.any(Object)
      )
    })

    it('encodes scraper name', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve([]) })
      await getScraperRuns('scraper/with/slash')
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining(encodeURIComponent('scraper/with/slash')),
        expect.any(Object)
      )
    })

    it('throws on 403', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, status: 403 })
      await expect(getScraperRuns('x')).rejects.toThrow('Acesso restrito a administradores')
    })
  })

  describe('updateScraperInterval', () => {
    it('returns updated interval on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ scraper_name: 'yt', run_interval_days: 3 }),
      })
      const result = await updateScraperInterval('yt', 3)
      expect(result).toEqual({ scraper_name: 'yt', run_interval_days: 3 })
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/admin/scrapers/yt/interval`,
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ run_interval_days: 3 }),
        })
      )
    })

    it('throws with detail message when response has detail string', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Intervalo inválido' }),
      })
      await expect(updateScraperInterval('yt', -1)).rejects.toThrow('Intervalo inválido')
    })

    it('throws generic message when detail is not string', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: { code: 'ERR' } }),
      })
      await expect(updateScraperInterval('yt', 0)).rejects.toThrow('Erro ao atualizar intervalo')
    })

    it('throws generic when json() fails', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.reject(new Error('parse error')),
      })
      await expect(updateScraperInterval('yt', 1)).rejects.toThrow('Erro ao atualizar intervalo')
    })
  })

  describe('toggleScraper', () => {
    it('returns result on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ scraper_name: 'yt', enabled: false }),
      })
      const result = await toggleScraper('yt', false)
      expect(result).toEqual({ scraper_name: 'yt', enabled: false })
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/admin/scrapers/yt/toggle`,
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ enabled: false }),
        })
      )
    })

    it('throws with detail when present', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Scraper not found' }),
      })
      await expect(toggleScraper('unknown', true)).rejects.toThrow('Scraper not found')
    })

    it('throws generic when detail is not string', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({}),
      })
      await expect(toggleScraper('yt', true)).rejects.toThrow('Erro ao atualizar toggle')
    })
  })

  describe('runScraperNow', () => {
    const mockResult: ScraperExecutionResult = {
      scraper_name: 'yt',
      executed: true,
      status: 'success',
      items_collected: 10,
      message: 'Done',
      started_at: '2024-01-15T10:00:00Z',
      finished_at: '2024-01-15T10:01:00Z',
    }

    it('returns execution result on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResult),
      })
      const result = await runScraperNow('yt')
      expect(result).toEqual(mockResult)
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/api/admin/scrapers/yt/run-now`,
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('throws with detail when present', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Scraper already running' }),
      })
      await expect(runScraperNow('yt')).rejects.toThrow('Scraper already running')
    })

    it('throws generic when not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({}),
      })
      await expect(runScraperNow('yt')).rejects.toThrow('Erro ao executar scraper')
    })
  })

  describe('authHeaders', () => {
    it('includes Authorization when token exists', async () => {
      mockGetStoredToken.mockReturnValue('t')
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve([]) })
      await getScrapersStatus()
      expect((fetch as jest.Mock).mock.calls[0][1].headers).toMatchObject({
        'Content-Type': 'application/json',
        Authorization: 'Bearer t',
      })
    })

    it('omits Authorization when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve([]) })
      await getScrapersStatus()
      expect((fetch as jest.Mock).mock.calls[0][1].headers).toEqual({ 'Content-Type': 'application/json' })
    })
  })
})
