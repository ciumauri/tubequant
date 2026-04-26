import {
  clearImageCache,
  getCachedBlobUrl,
  getOrFetchImageBlobUrl,
  invalidateImageCache,
  setCachedBlobUrl,
} from '@/lib/image-cache'

const urlPoly = globalThis.URL as typeof URL & {
  createObjectURL?: (b: Blob) => string
  revokeObjectURL?: (u: string) => void
}

describe('image-cache', () => {
  beforeAll(() => {
    if (typeof urlPoly.createObjectURL !== 'function') {
      urlPoly.createObjectURL = () => 'blob:poly'
    }
    if (typeof urlPoly.revokeObjectURL !== 'function') {
      urlPoly.revokeObjectURL = () => {}
    }
  })

  beforeEach(() => {
    clearImageCache()
    jest.useRealTimers()
  })

  afterEach(() => {
    clearImageCache()
  })

  it('setCachedBlobUrl and getCachedBlobUrl round-trip', () => {
    setCachedBlobUrl('a', 'blob:mock-a')
    expect(getCachedBlobUrl('a')).toBe('blob:mock-a')
  })

  it('getCachedBlobUrl returns null for missing key', () => {
    expect(getCachedBlobUrl('none')).toBeNull()
  })

  it('invalidateImageCache removes entry', () => {
    setCachedBlobUrl('x', 'blob:x')
    invalidateImageCache('x')
    expect(getCachedBlobUrl('x')).toBeNull()
  })

  it('replaces existing key and revokes old URL', () => {
    const revoke = jest.fn()
    const prev = urlPoly.revokeObjectURL
    urlPoly.revokeObjectURL = revoke
    setCachedBlobUrl('k', 'blob:old')
    setCachedBlobUrl('k', 'blob:new')
    expect(getCachedBlobUrl('k')).toBe('blob:new')
    expect(revoke).toHaveBeenCalledWith('blob:old')
    urlPoly.revokeObjectURL = prev
  })

  it('getOrFetchImageBlobUrl uses cache on second call', async () => {
    const fetchBlob = jest.fn().mockResolvedValue(new Blob(['x']))
    const prev = urlPoly.createObjectURL
    urlPoly.createObjectURL = () => 'blob:from-blob'
    const u1 = await getOrFetchImageBlobUrl('key1', fetchBlob)
    const u2 = await getOrFetchImageBlobUrl('key1', fetchBlob)
    expect(u1).toBe('blob:from-blob')
    expect(u2).toBe('blob:from-blob')
    expect(fetchBlob).toHaveBeenCalledTimes(1)
    urlPoly.createObjectURL = prev
  })

  it('getOrFetchImageBlobUrl returns null when fetchBlob returns null', async () => {
    const r = await getOrFetchImageBlobUrl('empty', async () => null)
    expect(r).toBeNull()
  })

  it('getOrFetchImageBlobUrl returns null when fetchBlob throws (rede / API offline)', async () => {
    const r = await getOrFetchImageBlobUrl('err', async () => {
      throw new TypeError('NetworkError when attempting to fetch resource.')
    })
    expect(r).toBeNull()
  })

  it('expires entries after TTL', () => {
    jest.useFakeTimers()
    jest.setSystemTime(new Date('2026-01-01T12:00:00Z'))
    setCachedBlobUrl('ttl', 'blob:ttl')
    expect(getCachedBlobUrl('ttl')).toBe('blob:ttl')
    jest.setSystemTime(new Date('2026-01-01T13:00:00Z'))
    expect(getCachedBlobUrl('ttl')).toBeNull()
    jest.useRealTimers()
  })

  it('evicts oldest when exceeding MAX_ENTRIES', () => {
    const noop = () => {}
    const prev = urlPoly.revokeObjectURL
    urlPoly.revokeObjectURL = noop
    for (let i = 0; i < 81; i++) {
      setCachedBlobUrl(`k${i}`, `blob:v${i}`)
    }
    expect(getCachedBlobUrl('k0')).toBeNull()
    expect(getCachedBlobUrl('k80')).toBe(`blob:v80`)
    urlPoly.revokeObjectURL = prev
    clearImageCache()
  })
})
