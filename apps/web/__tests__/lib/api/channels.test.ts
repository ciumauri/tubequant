/**
 * Tests for channels API functions
 */
import {
  listChannels,
  addChannel,
  refreshChannel,
  updateChannel,
  removeChannel,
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
})
