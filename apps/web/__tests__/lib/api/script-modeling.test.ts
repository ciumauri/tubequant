import { parseTranscriptSegmentsJson } from '@/lib/api/script-modeling'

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
})
