/**
 * Tests for channels API functions
 */
import {
  listChannels,
  addChannel,
  refreshChannel,
  updateChannel,
  removeChannel,
  analyzeChannel,
  modelChannel,
  modelChannelStrategy,
  getChannelGrowthHistory,
  parseChannelId,
  Channel,
} from '@/lib/api/channels'
import { getStoredToken } from '@/lib/api/auth'

// Mock fetch
global.fetch = jest.fn()

// Mock auth module
jest.mock('@/lib/api/auth')
const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>

describe('channels API', () => {
  const mockChannel: Channel = {
    id: 'UC123456789012345678901',
    user_id: 'user1',
    title: 'Test Channel',
    thumbnail_url: 'https://example.com/thumb.jpg',
    custom_url: 'testchannel',
    sub_count: 1000,
    view_count: 50000,
    video_count: 100,
    avg_views_baseline: 500,
    category: 'Tecnologia',
    last_updated: '2024-01-01T00:00:00Z',
    views_gained_7d: 1000,
    subscribers_gained_7d: 50,
    estimated_earnings_min_usd: 100,
    estimated_earnings_max_usd: 200,
  }

  beforeEach(() => {
    jest.clearAllMocks()
    mockGetStoredToken.mockReturnValue('test-token')
  })

  describe('listChannels', () => {
    it('successfully lists channels', async () => {
      const mockChannels = [mockChannel]

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannels),
      })

      const result = await listChannels()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels'),
        {
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
        }
      )
      expect(result).toEqual(mockChannels)
    })

    it('handles list channels error with detail message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Unauthorized' }),
      })

      await expect(listChannels()).rejects.toThrow('Unauthorized')
    })

    it('handles list channels error with generic message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.reject(new Error('Network error')),
      })

      await expect(listChannels()).rejects.toThrow('Erro ao listar canais')
    })

    it('returns empty array on 401 or auth-related error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: () => Promise.resolve({ detail: 'Token inválido' }),
      })
      const result = await listChannels()
      expect(result).toEqual([])
    })

    it('returns empty array when detail mentions token/authorization', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 403,
        json: () => Promise.resolve({ detail: 'Authorization required' }),
      })
      const result = await listChannels()
      expect(result).toEqual([])
    })

    it('returns data.items when response has items array', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ items: [mockChannel] }),
      })
      const result = await listChannels()
      expect(result).toEqual([mockChannel])
    })

    it('works without token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      const mockChannels = [mockChannel]

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannels),
      })

      await listChannels()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels'),
        {
          headers: {
            'Content-Type': 'application/json',
          },
        }
      )
    })
  })

  describe('addChannel', () => {
    it('successfully adds channel without category', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannel),
      })

      const result = await addChannel('UC123456789012345678901')

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels'),
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
          body: JSON.stringify({ channel_id: 'UC123456789012345678901' }),
        }
      )
      expect(result).toEqual(mockChannel)
    })

    it('successfully adds channel with category', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannel),
      })

      const result = await addChannel('UC123456789012345678901', 'Tecnologia')

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels'),
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
          body: JSON.stringify({ channel_id: 'UC123456789012345678901', category: 'Tecnologia' }),
        }
      )
      expect(result).toEqual(mockChannel)
    })

    it('trims category whitespace', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannel),
      })

      await addChannel('UC123456789012345678901', '  Tecnologia  ')

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels'),
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
          body: JSON.stringify({ channel_id: 'UC123456789012345678901', category: 'Tecnologia' }),
        }
      )
    })

    it('handles add channel error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Channel already exists' }),
      })

      await expect(addChannel('UC123456789012345678901')).rejects.toThrow('Channel already exists')
    })
  })

  describe('refreshChannel', () => {
    it('successfully refreshes channel', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannel),
      })

      const result = await refreshChannel('UC123456789012345678901')

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/UC123456789012345678901/refresh'),
        {
          method: 'PATCH',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
        }
      )
      expect(result).toEqual(mockChannel)
    })

    it('handles refresh channel error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Channel not found' }),
      })

      await expect(refreshChannel('UC123456789012345678901')).rejects.toThrow('Channel not found')
    })

    it('properly encodes channel ID in URL', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannel),
      })

      await refreshChannel('UC123456789012345678901/special')

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/UC123456789012345678901%2Fspecial/refresh'),
        expect.any(Object)
      )
    })
  })

  describe('updateChannel', () => {
    it('successfully updates channel category', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannel),
      })

      const result = await updateChannel('UC123456789012345678901', { category: 'Nova Categoria' })

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/UC123456789012345678901'),
        {
          method: 'PATCH',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
          body: JSON.stringify({ category: 'Nova Categoria' }),
        }
      )
      expect(result).toEqual(mockChannel)
    })

    it('successfully updates channel with null category', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockChannel),
      })

      const result = await updateChannel('UC123456789012345678901', { category: null })

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/UC123456789012345678901'),
        {
          method: 'PATCH',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
          body: JSON.stringify({ category: null }),
        }
      )
      expect(result).toEqual(mockChannel)
    })

    it('handles update channel error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Invalid category' }),
      })

      await expect(updateChannel('UC123456789012345678901', { category: 'Invalid' })).rejects.toThrow('Invalid category')
    })
  })

  describe('removeChannel', () => {
    it('successfully removes channel', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
      })

      await removeChannel('UC123456789012345678901')

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/UC123456789012345678901'),
        {
          method: 'DELETE',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
        }
      )
    })

    it('handles remove channel error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Channel not found' }),
      })

      await expect(removeChannel('UC123456789012345678901')).rejects.toThrow('Channel not found')
    })
  })

  describe('parseChannelId', () => {
    it('returns null for empty string', () => {
      expect(parseChannelId('')).toBeNull()
      expect(parseChannelId('   ')).toBeNull()
    })

    it('returns valid channel ID as-is', () => {
      const channelId = 'UC12345678901234567890ab' // 24 characters after UC
      expect(parseChannelId(channelId)).toBe(channelId)
    })

    it('extracts channel ID from youtube.com/channel/ URL', () => {
      const url = 'https://youtube.com/channel/UC12345678901234567890ab'
      expect(parseChannelId(url)).toBe('UC12345678901234567890ab')
    })

    it('extracts channel ID from www.youtube.com/channel/ URL', () => {
      const url = 'https://www.youtube.com/channel/UC12345678901234567890ab'
      expect(parseChannelId(url)).toBe('UC12345678901234567890ab')
    })

    it('extracts handle from youtube.com/@handle URL', () => {
      const url = 'https://youtube.com/@testchannel'
      expect(parseChannelId(url)).toBe('@testchannel')
    })

    it('extracts handle from www.youtube.com/@handle URL', () => {
      const url = 'https://www.youtube.com/@testchannel'
      expect(parseChannelId(url)).toBe('@testchannel')
    })

    it('returns handle with @ prefix when provided', () => {
      expect(parseChannelId('@testchannel')).toBe('@testchannel')
    })

    it('adds @ prefix to handle when not provided', () => {
      expect(parseChannelId('testchannel')).toBe('@testchannel')
    })

    it('handles complex handles with dots and hyphens', () => {
      expect(parseChannelId('test.channel-123')).toBe('@test.channel-123')
      expect(parseChannelId('@test.channel-123')).toBe('@test.channel-123')
    })

    it('returns null for invalid formats', () => {
      expect(parseChannelId('')).toBeNull() // Empty string
      expect(parseChannelId('https://example.com')).toBeNull()
      expect(parseChannelId('https://youtube.com/invalid')).toBeNull()
    })

    it('handles channel ID with special characters', () => {
      const channelId = 'UC12345678901234567890ab' // 24 characters after UC
      expect(parseChannelId(channelId)).toBe(channelId)
    })

    it('trims whitespace before parsing', () => {
      expect(parseChannelId('  @testchannel  ')).toBe('@testchannel')
      expect(parseChannelId('  UC12345678901234567890ab  ')).toBe('UC12345678901234567890ab')
    })
  })

  describe('analyzeChannel', () => {
    it('successfully analyzes channel', async () => {
      const analysis = { channel: mockChannel, message: 'OK' }
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(analysis),
      })
      const result = await analyzeChannel('UC123456789012345678901')
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/UC123456789012345678901/analyze'),
        expect.objectContaining({ headers: expect.any(Object) })
      )
      expect(result).toEqual(analysis)
    })

    it('handles analyze error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Canal não encontrado' }),
      })
      await expect(analyzeChannel('UC123456789012345678901')).rejects.toThrow('Canal não encontrado')
    })
  })

  describe('modelChannel', () => {
    it('successfully returns model response', async () => {
      const modelResponse = {
        channel_id: 'UC123',
        channel_title: 'Test',
        channel_thumbnail_url: 'https://thumb',
        total_videos_analyzed: 10,
        top_videos: [],
        pillars: [],
        trend: 'up' as const,
        suggested_titles: ['Title 1'],
      }
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(modelResponse),
      })
      const result = await modelChannel('https://youtube.com/@test')
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/model'),
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ channel_url_or_id: 'https://youtube.com/@test' }),
        })
      )
      expect(result).toEqual(modelResponse)
    })

    it('throws on 402 with plan message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 402,
        json: () => Promise.resolve({ detail: { message: 'Plan required' } }),
      })
      await expect(modelChannel('UC123')).rejects.toThrow('Plan required')
    })

    it('throws generic error on model failure', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 500,
        json: () => Promise.resolve({ detail: 'Erro ao modelar canal' }),
      })
      await expect(modelChannel('UC123')).rejects.toThrow('Erro ao modelar canal')
    })
  })

  describe('modelChannelStrategy', () => {
    it('successfully returns strategy titles', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ suggested_strategy_titles: ['A', 'B', 'C'] }),
      })
      const result = await modelChannelStrategy(['Pillar 1'], 'My Channel')
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/channels/model/strategy'),
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ pillar_labels: ['Pillar 1'], channel_title: 'My Channel' }),
        })
      )
      expect(result).toEqual({ suggested_strategy_titles: ['A', 'B', 'C'] })
    })

    it('throws on 402', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 402,
        json: () => Promise.resolve({ detail: { message: 'Creator/Pro required' } }),
      })
      await expect(modelChannelStrategy(['P1'])).rejects.toThrow('Creator/Pro required')
    })
  })

  describe('getChannelGrowthHistory', () => {
    it('successfully returns growth history', async () => {
      const history = [{ date: '2024-01-01', view_count: 1000, sub_count: 100, video_count: 10 }]
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(history),
      })
      const result = await getChannelGrowthHistory('UC123', 30)
      expect(fetch).toHaveBeenCalledWith(
        expect.stringMatching(/\/api\/channels\/UC123\/growth-history\?days=30/),
        expect.any(Object)
      )
      expect(result).toEqual(history)
    })

    it('uses default 30 days', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: () => Promise.resolve([]) })
      await getChannelGrowthHistory('UC123')
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('days=30'),
        expect.any(Object)
      )
    })

    it('handles growth history error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Erro ao carregar histórico' }),
      })
      await expect(getChannelGrowthHistory('UC123')).rejects.toThrow('Erro ao carregar histórico')
    })
  })
})
