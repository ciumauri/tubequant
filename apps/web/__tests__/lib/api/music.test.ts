/**
 * Tests for music API functions
 */
import {
  generateAudioPrompt,
  generateMusicKit,
  getMusicKits,
  deleteMusicKit,
  uploadAudioForRemix,
  generateRemix,
  buildKitZip,
  REMIX_PRESETS,
} from '@/lib/api/music'

const mockGetApiBaseUrl = jest.fn(() => 'https://api.test')
const mockGetAuthHeaders = jest.fn(() => ({ 'Content-Type': 'application/json', Authorization: 'Bearer token' }))

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: () => mockGetApiBaseUrl(),
  getAuthHeaders: () => mockGetAuthHeaders(),
}))

global.fetch = jest.fn()

describe('music API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  describe('generateAudioPrompt', () => {
    it('returns prompt and instrumental on success', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ prompt: 'Lofi, warm', instrumental: true }),
      })
      const result = await generateAudioPrompt({
        genre_base: 'Lofi Hip Hop',
        energy: 50,
        nostalgia: 30,
        instrumental: true,
      })
      expect(result).toEqual({ prompt: 'Lofi, warm', instrumental: true })
      expect(fetch).toHaveBeenCalledWith(
        'https://api.test/api/music/generate-audio-prompt',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            genre_base: 'Lofi Hip Hop',
            energy: 50,
            nostalgia: 30,
            era: null,
            genre_fusion: null,
            instrumental: true,
          }),
        })
      )
    })

    it('uses defaults for optional fields', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ prompt: 'x', instrumental: false }),
      })
      await generateAudioPrompt({ genre_base: 'Synthwave' })
      expect(fetch).toHaveBeenCalledWith(
        expect.any(String),
        expect.objectContaining({
          body: JSON.stringify({
            genre_base: 'Synthwave',
            energy: 50,
            nostalgia: 30,
            era: null,
            genre_fusion: null,
            instrumental: true,
          }),
        })
      )
    })

    it('throws with detail when res not ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Invalid genre' }),
      })
      await expect(generateAudioPrompt({ genre_base: 'x' })).rejects.toThrow('Invalid genre')
    })

    it('throws generic message when res not ok and no detail', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 500,
        json: () => Promise.resolve({}),
      })
      await expect(generateAudioPrompt({ genre_base: 'x' })).rejects.toThrow('Erro 500')
    })

    it('throws when res.json() fails on error response', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 502,
        json: () => Promise.reject(new Error('parse')),
      })
      await expect(generateAudioPrompt({ genre_base: 'x' })).rejects.toThrow('Erro 502')
    })
  })

  describe('generateMusicKit', () => {
    it('returns kit with tracks on success', async () => {
      const kit = {
        tracks: [{ title: 'Track 1', audio_url: 'https://a.com/1.mp3', duration: 240 }],
        youtube_ready_txt: 'Youtube text',
        seo_txt: 'SEO text',
        id: 'kit-1',
        created_at: '2026-01-01',
      }
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(kit),
      })
      const result = await generateMusicKit({
        genre_base: 'Lofi',
        num_tracks: 3,
        album_title: 'My Album',
      })
      expect(result).toEqual(kit)
      expect(fetch).toHaveBeenCalledWith(
        'https://api.test/api/music/generate-music-kit',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            genre_base: 'Lofi',
            energy: 50,
            nostalgia: 30,
            era: null,
            genre_fusion: null,
            instrumental: true,
            num_tracks: 3,
            album_title: 'My Album',
            model: 'V4',
          }),
        })
      )
    })

    it('throws when res not ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Quota exceeded' }),
      })
      await expect(generateMusicKit({ genre_base: 'x' })).rejects.toThrow('Quota exceeded')
    })
  })

  describe('getMusicKits', () => {
    it('returns list of kits on success', async () => {
      const kits = { kits: [{ id: '1', album_title: 'A1', tracks: [], youtube_ready_txt: '', seo_txt: '', created_at: null }] }
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(kits),
      })
      const result = await getMusicKits()
      expect(result).toEqual(kits)
      expect(fetch).toHaveBeenCalledWith('https://api.test/api/music/kits', expect.objectContaining({ method: 'GET' }))
    })

    it('throws when res not ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Unauthorized' }),
      })
      await expect(getMusicKits()).rejects.toThrow('Unauthorized')
    })
  })

  describe('deleteMusicKit', () => {
    it('resolves on success', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await expect(deleteMusicKit('kit-123')).resolves.toBeUndefined()
      expect(fetch).toHaveBeenCalledWith(
        'https://api.test/api/music/kits/kit-123',
        expect.objectContaining({ method: 'DELETE' })
      )
    })

    it('encodes kit id in url', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await deleteMusicKit('kit/with/slash')
      expect(fetch).toHaveBeenCalledWith(
        'https://api.test/api/music/kits/kit%2Fwith%2Fslash',
        expect.any(Object)
      )
    })

    it('throws when res not ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Not found' }),
      })
      await expect(deleteMusicKit('x')).rejects.toThrow('Not found')
    })
  })

  describe('REMIX_PRESETS', () => {
    it('exports preset list with id and labelKey', () => {
      expect(REMIX_PRESETS.length).toBeGreaterThan(0)
      REMIX_PRESETS.forEach((p) => {
        expect(p).toHaveProperty('id')
        expect(p).toHaveProperty('labelKey')
      })
    })
  })

  describe('uploadAudioForRemix', () => {
    const file = new File(['x'], 'test.mp3', { type: 'audio/mpeg' })

    beforeEach(() => {
      const storage: Record<string, string> = {}
      jest.spyOn(Storage.prototype, 'getItem').mockImplementation((k: string) => storage[k] ?? null)
    })

    it('returns upload_url on success', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ upload_url: 'https://storage/upload' }),
      })
      const result = await uploadAudioForRemix(file)
      expect(result).toEqual({ upload_url: 'https://storage/upload' })
      expect(fetch).toHaveBeenCalledWith(
        'https://api.test/api/music/upload-audio',
        expect.objectContaining({
          method: 'POST',
          body: expect.any(FormData),
        })
      )
    })

    it('throws when res not ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'File too large' }),
      })
      await expect(uploadAudioForRemix(file)).rejects.toThrow('File too large')
    })
  })

  describe('generateRemix', () => {
    it('returns task_id and optional tracks on success', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () =>
          Promise.resolve({
            task_id: 'task-1',
            status: 'completed',
            tracks: [{ title: 'Remix', audio_url: 'https://a.com/r.mp3' }],
          }),
      })
      const result = await generateRemix({
        upload_url: 'https://storage/up',
        remix_preset: 'lofi_study_mix',
        influence: 70,
        wait: true,
      })
      expect(result.task_id).toBe('task-1')
      expect(result.tracks).toHaveLength(1)
      expect(fetch).toHaveBeenCalledWith(
        'https://api.test/api/music/generate-remix',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            upload_url: 'https://storage/up',
            remix_preset: 'lofi_study_mix',
            influence: 70,
            title: 'TubeQuant Remix',
            model: 'V5',
            wait: true,
          }),
        })
      )
    })

    it('uses default influence, title and wait', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ task_id: 't' }),
      })
      await generateRemix({ upload_url: 'u', remix_preset: 'acoustic_soul' })
      expect(fetch).toHaveBeenCalledWith(
        expect.any(String),
        expect.objectContaining({
          body: JSON.stringify({
            upload_url: 'u',
            remix_preset: 'acoustic_soul',
            influence: 65,
            title: 'TubeQuant Remix',
            model: 'V5',
            wait: false,
          }),
        })
      )
    })

    it('throws when res not ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Preset invalid' }),
      })
      await expect(
        generateRemix({ upload_url: 'u', remix_preset: 'x' })
      ).rejects.toThrow('Preset invalid')
    })
  })

  describe('buildKitZip', () => {
    it('returns blob on success', async () => {
      const blob = new Blob(['zip content'], { type: 'application/zip' })
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        blob: () => Promise.resolve(blob),
      })
      const result = await buildKitZip({
        tracks: [{ title: 'T1', audio_url: 'https://a.com/1.mp3' }],
        youtube_ready_txt: 'yt',
        seo_txt: 'seo',
        album_title: 'Album',
      })
      expect(result).toBe(blob)
      expect(fetch).toHaveBeenCalledWith(
        'https://api.test/api/music/build-kit-zip',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            tracks: [{ title: 'T1', audio_url: 'https://a.com/1.mp3' }],
            youtube_ready_txt: 'yt',
            seo_txt: 'seo',
            album_title: 'Album',
          }),
        })
      )
    })

    it('uses default album_title', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: true, blob: () => Promise.resolve(new Blob()) })
      await buildKitZip({ tracks: [], youtube_ready_txt: '', seo_txt: '' })
      const call = (fetch as jest.Mock).mock.calls[0]
      const body = JSON.parse(call[1].body) as { album_title?: string }
      expect(body.album_title).toBe('Mix 2026')
    })

    it('throws when res not ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Build failed' }),
      })
      await expect(
        buildKitZip({ tracks: [], youtube_ready_txt: '', seo_txt: '' })
      ).rejects.toThrow('Build failed')
    })
  })
})
