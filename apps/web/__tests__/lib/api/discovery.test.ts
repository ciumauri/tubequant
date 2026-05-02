/**
 * Testes da API de discovery
 */
import {
  searchChannels,
  getNiches,
  getRecommendations,
  type ChannelResult,
  type NicheResult,
} from '@/lib/api/discovery'
import { getStoredToken } from '@/lib/api/auth'

global.fetch = jest.fn()

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: () => 'http://api.test',
}))
jest.mock('@/lib/api/auth')
const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>

describe('discovery API', () => {
  const mockChannel: ChannelResult = {
    channel_id: 'UC123',
    title: 'Canal Teste',
    description: 'Desc',
    thumbnail_url: 'http://thumb.jpg',
    subscriber_count: 10000,
    video_count: 100,
    avg_views_per_video: 5000,
    country: 'BR',
    published_at: '2020-01-01',
  }

  const mockNiche: NicheResult = {
    id: 'tech',
    name: 'Tecnologia',
    description: 'Canais de tech',
  }

  beforeEach(() => {
    jest.clearAllMocks()
    mockGetStoredToken.mockReturnValue('test-token')
  })

  describe('searchChannels', () => {
    it('retorna canais quando busca com parâmetros', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([mockChannel]),
      })

      const result = await searchChannels({
        q: 'react',
        min_subscribers: 1000,
        country: 'BR',
        max_results: 20,
      })

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/discovery/search'),
        expect.objectContaining({
          headers: { Authorization: 'Bearer test-token' },
        })
      )
      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('q=react')
      expect(url).toContain('min_subscribers=1000')
      expect(url).toContain('country=BR')
      expect(url).toContain('max_results=20')
      expect(result).toEqual([mockChannel])
    })

    it('lança erro quando usuário não está logado', async () => {
      mockGetStoredToken.mockReturnValue(null)

      await expect(searchChannels({ q: 'test' })).rejects.toThrow(
        'Faça login para buscar canais'
      )
      expect(fetch).not.toHaveBeenCalled()
    })

    it('retorna array vazio em erro de quota', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'quota exceeded' }),
      })

      const result = await searchChannels({ q: 'test' })

      expect(result).toEqual([])
    })

    it('retorna array vazio quando detail contém "exceeded"', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'API quota exceeded for today' }),
      })

      const result = await searchChannels({ q: 'test' })

      expect(result).toEqual([])
    })

    it('lança com mensagem do servidor quando não é quota', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Invalid search' }),
      })

      await expect(searchChannels({ q: 'test' })).rejects.toThrow('Invalid search')
    })

    it('formata detail de validação FastAPI (array) sem estourar', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 422,
        statusText: 'Unprocessable Entity',
        json: () =>
          Promise.resolve({
            detail: [{ type: 'missing', loc: ['query', 'q'], msg: 'Field required' }],
          }),
      })

      await expect(searchChannels({ q: 'test' })).rejects.toThrow(/Field required/)
    })

    it('inclui max_subscribers na query quando informado', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([mockChannel]),
      })

      await searchChannels({ q: 'x', max_subscribers: 500000 })

      const url = (fetch as jest.Mock).mock.calls[0][0] as string
      expect(url).toContain('max_subscribers=500000')
    })

    it('lança erro genérico quando response.json falha', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 500,
        statusText: 'Internal Server Error',
        json: () => Promise.reject(new Error('parse error')),
      })

      await expect(searchChannels({ q: 'test' })).rejects.toThrow(/Erro 500: Internal Server Error/)
    })
  })

  describe('getNiches', () => {
    it('retorna lista de nichos', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([mockNiche]),
      })

      const result = await getNiches()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/discovery/niches'),
        expect.objectContaining({
          headers: { Authorization: 'Bearer test-token' },
        })
      )
      expect(result).toEqual([mockNiche])
    })

    it('lança erro quando usuário não está logado', async () => {
      mockGetStoredToken.mockReturnValue(null)

      await expect(getNiches()).rejects.toThrow('Faça login para ver os nichos')
      expect(fetch).not.toHaveBeenCalled()
    })

    it('retorna array vazio em erro de quota', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'quota exceeded' }),
      })

      const result = await getNiches()

      expect(result).toEqual([])
    })

    it('lança com mensagem do servidor quando não é quota', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Server error' }),
      })

      await expect(getNiches()).rejects.toThrow('Server error')
    })
  })

  describe('getRecommendations', () => {
    it('retorna recomendações por nicho', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([mockChannel]),
      })

      const result = await getRecommendations({ niche: 'tech', limit: 5 })

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/discovery/recommendations'),
        expect.any(Object)
      )
      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('niche=tech')
      expect(url).toContain('limit=5')
      expect(result).toEqual([mockChannel])
    })

    it('lança erro quando usuário não está logado', async () => {
      mockGetStoredToken.mockReturnValue(null)

      await expect(getRecommendations({ niche: 'tech' })).rejects.toThrow(
        'Faça login para ver recomendações'
      )
      expect(fetch).not.toHaveBeenCalled()
    })

    it('retorna array vazio em erro de quota', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'quota exceeded' }),
      })

      const result = await getRecommendations({ niche: 'tech' })

      expect(result).toEqual([])
    })

    it('lança com detail quando response não é ok e não é quota', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Niche not found' }),
      })

      await expect(getRecommendations({ niche: 'unknown' })).rejects.toThrow(
        'Niche not found'
      )
    })
  })
})
