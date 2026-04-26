import { parseTranscriptSegmentsJson, runMirrorModeling } from '@/lib/api/script-modeling'
import { ApiAuthError } from '@/lib/api/dashboard'

jest.mock('@/lib/api/config', () => ({ getApiBaseUrl: () => 'http://api.test' }))
jest.mock('@/lib/api/auth', () => ({ getStoredToken: () => 'tok' }))

describe('parseTranscriptSegmentsJson', () => {
  it('parses array of segments', () => {
    const raw = JSON.stringify([
      { start: 0, end: 1, text: 'hello' },
      { start: 1, end: 2, text: 'world' },
    ])
    const r = parseTranscriptSegmentsJson(raw)
    expect(r.ok).toBe(true)
    if (!r.ok) return
    expect(r.segments).toHaveLength(2)
    expect(r.segments[0]).toEqual({ start: 0, end: 1, text: 'hello' })
  })

  it('parses { segments: [...] }', () => {
    const r = parseTranscriptSegmentsJson(
      JSON.stringify({ segments: [{ start: 0, end: 2.5, text: 'ok' }] })
    )
    expect(r.ok).toBe(true)
    if (!r.ok) return
    expect(r.segments).toHaveLength(1)
  })

  it('rejects empty', () => {
    const r = parseTranscriptSegmentsJson('')
    expect(r.ok).toBe(false)
    if (r.ok) return
    expect(r.error).toMatch(/vazio/i)
  })

  it('rejects invalid JSON', () => {
    const r = parseTranscriptSegmentsJson('{')
    expect(r.ok).toBe(false)
    if (r.ok) return
    expect(r.error).toMatch(/inválido/i)
  })

  it('rejects object without segments', () => {
    const r = parseTranscriptSegmentsJson('{"foo":1}')
    expect(r.ok).toBe(false)
    if (r.ok) return
    expect(r.error).toMatch(/array de segmentos|segments/i)
  })

  it('accepts result.segments wrapper', () => {
    const r = parseTranscriptSegmentsJson(
      JSON.stringify({ result: { segments: [{ start: 0, end: 1, text: 'hi' }] } })
    )
    expect(r.ok).toBe(true)
    if (!r.ok) return
    expect(r.segments).toHaveLength(1)
  })

  it('skips invalid rows and requires at least one segment', () => {
    const r = parseTranscriptSegmentsJson(
      JSON.stringify([{ start: 0, end: 0, text: '' }, null, { start: 0, end: 1, text: 'ok' }])
    )
    expect(r.ok).toBe(true)
    if (!r.ok) return
    expect(r.segments).toEqual([{ start: 0, end: 1, text: 'ok' }])
  })

  it('rejects when no valid segments', () => {
    const r = parseTranscriptSegmentsJson(JSON.stringify([{ start: 0, end: 0, text: '' }]))
    expect(r.ok).toBe(false)
    if (r.ok) return
    expect(r.error).toMatch(/Nenhum segmento válido/i)
  })
})

describe('runMirrorModeling', () => {
  beforeEach(() => {
    global.fetch = jest.fn() as jest.Mock
  })

  const body = {
    segments: [{ start: 0, end: 1, text: 'x' }],
    niche: 'n',
    subniche: 's',
    topic: 't',
  }

  it('retorna JSON em sucesso', async () => {
    const res = {
      final_script: 'ok',
      total_duration_sec: 1,
      original_wpm: 100,
      target_word_count: 50,
      final_word_count: 40,
      status: 'ok',
      warnings: [],
      chunks: [],
    }
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      status: 200,
      json: () => Promise.resolve(res),
    })
    await expect(runMirrorModeling(body)).resolves.toEqual(res)
  })

  it('lança ApiAuthError em 401', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValue({ ok: false, status: 401 })
    await expect(runMirrorModeling(body)).rejects.toBeInstanceOf(ApiAuthError)
  })

  it('lança Error com detail do JSON quando não ok', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: false,
      status: 500,
      statusText: 'Err',
      json: () => Promise.resolve({ detail: 'falhou' }),
    })
    await expect(runMirrorModeling(body)).rejects.toThrow('falhou')
  })

  it('lança Error quando JSON de erro falha', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: false,
      status: 502,
      statusText: 'Bad Gateway',
      json: () => Promise.reject(new Error('parse')),
    })
    await expect(runMirrorModeling(body)).rejects.toThrow('Bad Gateway')
  })
})
