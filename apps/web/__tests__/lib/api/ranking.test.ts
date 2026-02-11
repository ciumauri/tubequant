/**
 * Testes da API de ranking
 */
import {
  getChannelRanking,
  getCategoryRanking,
  getGlobalRanking,
  getGrowthRanking,
  getChannelGrade,
  getSimilarChannels,
  compareChannels,
  type ChannelRanking,
  type RankingResponse,
  type ChannelGrade,
} from '@/lib/api/ranking'

global.fetch = jest.fn()

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: jest.fn(() => 'http://api.test'),
}))

describe('ranking API', () => {
  const mockChannel: ChannelRanking = {
    channel_id: 'UC123',
    title: 'Canal Teste',
    thumbnail_url: 'http://thumb.jpg',
    sub_count: 1_000_000,
    view_count: 50_000_000,
    video_count: 500,
    category: 'Tecnologia',
    grade: 'A',
    global_rank: 1,
    category_rank: 1,
    country_rank: null,
    growth_7d: 5.2,
    growth_30d: 12.1,
    estimated_monthly_earnings: 1000,
    created_at: '2024-01-01T00:00:00Z',
  }

  const mockRankingResponse: RankingResponse = {
    channels: [mockChannel],
    total: 1,
    has_more: false,
    filters_applied: {},
  }

  beforeEach(() => {
    jest.clearAllMocks()
    Storage.prototype.getItem = jest.fn((key: string) =>
      key === 'access_token' ? 'test-token' : null
    )
  })

  describe('getChannelRanking', () => {
    it('chama a API com filtros e retorna ranking', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockRankingResponse),
      })

      const result = await getChannelRanking({
        category: 'Tecnologia',
        sort_by: 'growth',
        order: 'desc',
        limit: 50,
        offset: 0,
      })

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/ranking'),
        expect.objectContaining({
          headers: expect.objectContaining({
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          }),
        })
      )
      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('category=Tecnologia')
      expect(url).toContain('sort_by=growth')
      expect(url).toContain('order=desc')
      expect(url).toContain('limit=50')
      // offset só é enviado quando > 0 (falsy não é adicionado)
      expect(result).toEqual(mockRankingResponse)
    })

    it('chama sem token quando localStorage não tem access_token', async () => {
      Storage.prototype.getItem = jest.fn(() => null)
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockRankingResponse),
      })

      await getChannelRanking({})

      expect(fetch).toHaveBeenCalledWith(
        expect.any(String),
        expect.objectContaining({
          headers: { 'Content-Type': 'application/json' },
        })
      )
    })

    it('lança erro quando resposta não é ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: false })

      await expect(getChannelRanking({})).rejects.toThrow(
        'Erro ao buscar ranking de canais'
      )
    })
  })

  describe('getCategoryRanking', () => {
    it('retorna apenas channels da categoria', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockRankingResponse),
      })

      const result = await getCategoryRanking('Jogos', 20)

      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('category=Jogos')
      expect(url).toContain('sort_by=subscribers')
      expect(url).toContain('order=desc')
      expect(url).toContain('limit=20')
      expect(result).toEqual([mockChannel])
    })
  })

  describe('getGlobalRanking', () => {
    it('retorna ranking global com limit default', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockRankingResponse),
      })

      const result = await getGlobalRanking()

      const url = (fetch as jest.Mock).mock.calls[0][0]
      expect(url).toContain('sort_by=subscribers')
      expect(url).toContain('order=desc')
      expect(url).toContain('limit=100')
      expect(result).toEqual([mockChannel])
    })
  })

  describe('getGrowthRanking', () => {
    it('chama endpoint de growth e retorna canais', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([mockChannel]),
      })

      const result = await getGrowthRanking(7, 50)

      expect(fetch).toHaveBeenCalledWith(
        'http://api.test/api/channels/ranking/growth?days=7&limit=50',
        expect.any(Object)
      )
      expect(result).toEqual([mockChannel])
    })

    it('lança erro quando resposta não é ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: false })

      await expect(getGrowthRanking(30)).rejects.toThrow(
        'Erro ao buscar ranking de crescimento'
      )
    })
  })

  describe('getChannelGrade', () => {
    it('retorna grade do canal', async () => {
      const mockGrade: ChannelGrade = {
        grade: 'A+',
        score: 92,
        factors: {
          growth_rate: 0.8,
          engagement_rate: 0.7,
          consistency: 0.9,
          quality_score: 0.85,
        },
        explanation: 'Canal de alta performance',
      }
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockGrade),
      })

      const result = await getChannelGrade('UC123')

      expect(fetch).toHaveBeenCalledWith(
        'http://api.test/api/channels/UC123/grade',
        expect.any(Object)
      )
      expect(result).toEqual(mockGrade)
    })

    it('lança erro quando resposta não é ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: false })

      await expect(getChannelGrade('UC123')).rejects.toThrow(
        'Erro ao calcular grade do canal'
      )
    })
  })

  describe('getSimilarChannels', () => {
    it('retorna canais similares com limit', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([mockChannel]),
      })

      const result = await getSimilarChannels('UC123', 10)

      expect(fetch).toHaveBeenCalledWith(
        'http://api.test/api/channels/UC123/similar?limit=10',
        expect.any(Object)
      )
      expect(result).toEqual([mockChannel])
    })

    it('lança erro quando resposta não é ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: false })

      await expect(getSimilarChannels('UC123')).rejects.toThrow(
        'Erro ao buscar canais similares'
      )
    })
  })

  describe('compareChannels', () => {
    it('retorna comparação entre dois canais', async () => {
      const mockComparison = {
        channel1: mockChannel,
        channel2: { ...mockChannel, channel_id: 'UC456', title: 'Outro' },
        comparison: {
          winner_subscribers: 'channel1',
          winner_views: 'channel1',
          winner_growth: 'channel2',
          winner_grade: 'channel1',
        },
      }
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockComparison),
      })

      const result = await compareChannels('UC123', 'UC456')

      expect(fetch).toHaveBeenCalledWith(
        'http://api.test/api/channels/compare?channel1=UC123&channel2=UC456',
        expect.any(Object)
      )
      expect(result).toEqual(mockComparison)
    })

    it('lança erro quando resposta não é ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: false })

      await expect(compareChannels('UC123', 'UC456')).rejects.toThrow(
        'Erro ao comparar canais'
      )
    })
  })
})
