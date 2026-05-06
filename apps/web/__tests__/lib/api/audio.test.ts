/**
 * Tests for audio API functions
 */
import {
  listAudioProviders,
  listAudioConfigs,
  createAudioConfig,
  updateAudioConfig,
  getAudioConfigCredentials,
  deleteAudioConfig,
  toggleAudioConfig,
  setPrimaryAudioConfig,
  testAudioConnection,
  testAudioGeneration,
  generateNarration,
  generateNarrationAsync,
  getNarrationStatus,
  getAudioDownloadUrl,
  fetchAudioAsBlobUrl,
  listNoizVoices,
  listPollyVoices,
  type AudioConfig,
  type AudioProvider,
} from '@/lib/api/audio'

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: () => 'http://api.test',
  getAuthHeaders: () => ({ Authorization: 'Bearer test-token', 'Content-Type': 'application/json' }),
}))

const mockProvider: AudioProvider = {
  id: 'elevenlabs',
  name: 'ElevenLabs',
  voices: [{ id: 'adam', name: 'Adam' }],
  models: [{ id: 'eleven_multilingual_v2', name: 'Multilingual v2', free: true }],
}

const mockConfig: AudioConfig = {
  id: 'cfg-1',
  provider_id: 'elevenlabs',
  display_name: 'My Config',
  is_enabled: true,
  is_primary: true,
  voice_settings: {},
  custom_settings: {},
}

describe('audio API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    global.fetch = jest.fn()
  })

  describe('listAudioProviders', () => {
    it('returns providers on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ providers: [mockProvider] }),
      })
      const result = await listAudioProviders()
      expect(result.providers).toHaveLength(1)
      expect(result.providers[0].id).toBe('elevenlabs')
    })

    it('throws on non-ok response', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(listAudioProviders()).rejects.toThrow('Erro ao listar provedores de áudio')
    })
  })

  describe('listAudioConfigs', () => {
    it('returns configs on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve([mockConfig]),
      })
      const result = await listAudioConfigs()
      expect(result).toHaveLength(1)
      expect(result[0].id).toBe('cfg-1')
    })

    it('throws on non-ok response', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(listAudioConfigs()).rejects.toThrow('Erro ao listar configs de áudio')
    })
  })

  describe('createAudioConfig', () => {
    it('sends POST and returns created config', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockConfig),
      })
      const result = await createAudioConfig({
        provider_id: 'elevenlabs',
        display_name: 'Test',
        credentials: { api_key: 'sk-x' },
      })
      expect(result.id).toBe('cfg-1')
      expect(global.fetch).toHaveBeenCalledWith(
        'http://api.test/api/audio/configs',
        expect.objectContaining({ method: 'POST', body: expect.any(String) })
      )
    })

    it('throws with detail when res not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Invalid credentials' }),
      })
      await expect(
        createAudioConfig({ provider_id: 'x', credentials: {} })
      ).rejects.toThrow('Invalid credentials')
    })
  })

  describe('updateAudioConfig', () => {
    it('sends PUT and returns updated config', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ ...mockConfig, display_name: 'Updated' }),
      })
      const result = await updateAudioConfig('cfg-1', { display_name: 'Updated' })
      expect(result.display_name).toBe('Updated')
      expect(global.fetch).toHaveBeenCalledWith(
        'http://api.test/api/audio/configs/cfg-1',
        expect.objectContaining({ method: 'PUT' })
      )
    })

    it('throws with detail when res not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Not found' }),
      })
      await expect(updateAudioConfig('x', {})).rejects.toThrow('Not found')
    })
  })

  describe('getAudioConfigCredentials', () => {
    it('returns config with credentials', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ ...mockConfig, credentials: { api_key: 'sk-secret' } }),
      })
      const result = await getAudioConfigCredentials('cfg-1')
      expect(result.credentials).toEqual({ api_key: 'sk-secret' })
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(getAudioConfigCredentials('x')).rejects.toThrow('Erro ao obter credenciais')
    })
  })

  describe('deleteAudioConfig', () => {
    it('sends DELETE and resolves', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true })
      await deleteAudioConfig('cfg-1')
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/audio/configs/cfg-1'),
        expect.objectContaining({ method: 'DELETE' })
      )
    })

    it('throws with detail when res not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Forbidden' }),
      })
      await expect(deleteAudioConfig('x')).rejects.toThrow('Forbidden')
    })
  })

  describe('toggleAudioConfig', () => {
    it('returns is_enabled', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ id: 'cfg-1', is_enabled: false }),
      })
      const result = await toggleAudioConfig('cfg-1')
      expect(result.is_enabled).toBe(false)
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(toggleAudioConfig('x')).rejects.toThrow('Erro ao alternar config')
    })
  })

  describe('testAudioConnection', () => {
    it('returns success and message', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ success: true, message: 'OK' }),
      })
      const result = await testAudioConnection('elevenlabs', { api_key: 'sk-x' })
      expect(result.success).toBe(true)
      expect(result.message).toBe('OK')
    })

    it('returns debug when present', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () =>
          Promise.resolve({
            success: false,
            message: 'Fail',
            debug: { status: 401, body_preview: 'x', used_proxy: true },
          }),
      })
      const result = await testAudioConnection('elevenlabs', {})
      expect(result.debug?.status).toBe(401)
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({}),
      })
      await expect(testAudioConnection('x', {})).rejects.toThrow('Erro ao testar conexão')
    })
  })

  describe('testAudioGeneration', () => {
    it('returns download_url', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ download_url: '/audio/out.mp3', file_path: '/tmp/out.mp3', provider: 'elevenlabs' }),
      })
      const result = await testAudioGeneration({
        provider_id: 'elevenlabs',
        credentials: { api_key: 'sk-x' },
        voice_id: 'adam',
      })
      expect(result.download_url).toBe('/audio/out.mp3')
    })

    it('throws with detail when res not ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Quota exceeded' }),
      })
      await expect(
        testAudioGeneration({ provider_id: 'x', credentials: {}, voice_id: 'v' })
      ).rejects.toThrow('Quota exceeded')
    })
  })

  describe('setPrimaryAudioConfig', () => {
    it('returns id and is_primary', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ id: 'cfg-1', is_primary: true }),
      })
      const result = await setPrimaryAudioConfig('cfg-1')
      expect(result.is_primary).toBe(true)
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(setPrimaryAudioConfig('x')).rejects.toThrow('Erro ao definir config primária')
    })
  })

  describe('generateNarration', () => {
    it('returns file_path and download_url', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () =>
          Promise.resolve({
            file_path: '/tmp/nar.mp3',
            download_url: '/api/audio/file/nar.mp3',
            provider: 'elevenlabs',
          }),
      })
      const result = await generateNarration({ text: 'Hello' })
      expect(result.download_url).toBeDefined()
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 500,
        json: () => Promise.resolve({}),
      })
      await expect(generateNarration({ text: 'x' })).rejects.toThrow()
    })
  })

  describe('generateNarrationAsync', () => {
    it('returns task_id and status_url', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () =>
          Promise.resolve({ task_id: 't1', status_url: '/api/audio/status/t1' }),
      })
      const result = await generateNarrationAsync({ text: 'Hello' })
      expect(result.task_id).toBe('t1')
    })
  })

  describe('getNarrationStatus', () => {
    it('returns status and progress', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () =>
          Promise.resolve({
            task_id: 't1',
            status: 'completed',
            progress: 100,
            download_url: '/api/audio/out.mp3',
          }),
      })
      const result = await getNarrationStatus('t1')
      expect(result.status).toBe('completed')
      expect(result.progress).toBe(100)
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Task not found' }),
      })
      await expect(getNarrationStatus('x')).rejects.toThrow('Task not found')
    })
  })

  describe('getAudioDownloadUrl', () => {
    it('builds absolute URL with base', () => {
      const url = getAudioDownloadUrl('/api/audio/file/x.mp3')
      expect(url).toBe('http://api.test/api/audio/file/x.mp3')
    })

    it('adds leading slash if path does not start with /', () => {
      const url = getAudioDownloadUrl('api/audio/file/x.mp3')
      expect(url).toBe('http://api.test/api/audio/file/x.mp3')
    })
  })

  describe('listNoizVoices', () => {
    it('returns voices on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () =>
          Promise.resolve({
            voices: [{ id: 'a', name: 'Voice A', type: 'built-in' }],
            total: 1,
          }),
      })
      const result = await listNoizVoices('cfg-n1')
      expect(result.total).toBe(1)
      expect(result.voices[0].id).toBe('a')
      expect(global.fetch).toHaveBeenCalledWith(
        'http://api.test/api/audio/noiz/voices?config_id=cfg-n1',
        expect.any(Object),
      )
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'bad' }),
      })
      await expect(listNoizVoices('x')).rejects.toThrow('bad')
    })
  })

  describe('listPollyVoices', () => {
    it('returns voices and engines on success', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () =>
          Promise.resolve({
            voices: [{ id: 'Camila', name: 'Camila', language_code: 'pt-BR' }],
            engines: [{ id: 'neural', name: 'Neural' }],
            total: 1,
          }),
      })
      const result = await listPollyVoices('cfg-p1')
      expect(result.total).toBe(1)
      expect(result.voices[0].id).toBe('Camila')
      expect(result.engines[0].id).toBe('neural')
      expect(global.fetch).toHaveBeenCalledWith(
        'http://api.test/api/audio/polly/voices?config_id=cfg-p1',
        expect.any(Object),
      )
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'denied' }),
      })
      await expect(listPollyVoices('x')).rejects.toThrow('denied')
    })
  })

  describe('fetchAudioAsBlobUrl', () => {
    it('fetches with auth and returns blob URL', async () => {
      const blob = new Blob(['audio'], { type: 'audio/mpeg' })
      const createObjectURL = jest.fn(() => 'blob:mock-url')
      const revokeObjectURL = jest.fn()
      global.URL.createObjectURL = createObjectURL
      global.URL.revokeObjectURL = revokeObjectURL
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        blob: () => Promise.resolve(blob),
      })
      const result = await fetchAudioAsBlobUrl('/api/audio/file/x.mp3')
      expect(result).toBe('blob:mock-url')
      expect(createObjectURL).toHaveBeenCalledWith(blob)
      expect(global.fetch).toHaveBeenCalledWith(
        'http://api.test/api/audio/file/x.mp3',
        expect.objectContaining({ headers: expect.any(Object) })
      )
    })

    it('throws on non-ok', async () => {
      ;(global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false })
      await expect(fetchAudioAsBlobUrl('/x')).rejects.toThrow('Erro ao carregar áudio')
    })
  })
})
