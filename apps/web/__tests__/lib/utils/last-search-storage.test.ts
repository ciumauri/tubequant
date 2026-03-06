import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage'

const PREFIX = 'tubequant_last_search_'

describe('last-search-storage', () => {
  beforeEach(() => {
    sessionStorage.clear()
  })

  describe('getLastSearch', () => {
    it('returns null when key is not in storage', () => {
      expect(getLastSearch('missing')).toBeNull()
    })

    it('returns parsed object when getItem returns valid JSON string', () => {
      const data = { q: 'test', country: 'BR' }
      const origGetItem = window.sessionStorage.getItem.bind(window.sessionStorage)
      window.sessionStorage.getItem = jest.fn((key: string) => {
        if (key === PREFIX + 'video_explorer') return JSON.stringify(data)
        return origGetItem(key)
      })
      expect(getLastSearch('video_explorer')).toEqual(data)
      window.sessionStorage.getItem = origGetItem
    })

    it('returns null when stored value is invalid JSON', () => {
      const origGetItem = window.sessionStorage.getItem.bind(window.sessionStorage)
      window.sessionStorage.getItem = jest.fn(() => 'not json {{{')
      expect(getLastSearch('broken')).toBeNull()
      window.sessionStorage.getItem = origGetItem
    })

    it('returns null when stored value is empty string', () => {
      const origGetItem = window.sessionStorage.getItem.bind(window.sessionStorage)
      window.sessionStorage.getItem = jest.fn(() => '')
      expect(getLastSearch('empty')).toBeNull()
      window.sessionStorage.getItem = origGetItem
    })
  })

  describe('setLastSearch', () => {
    it('calls sessionStorage.setItem with correct key and stringified data', () => {
      const setItemSpy = jest.fn()
      const origSetItem = window.sessionStorage.setItem.bind(window.sessionStorage)
      window.sessionStorage.setItem = setItemSpy
      setLastSearch('channel_discovery', { q: 'tech', minSubs: 1000 })
      expect(setItemSpy).toHaveBeenCalledWith(
        PREFIX + 'channel_discovery',
        JSON.stringify({ q: 'tech', minSubs: 1000 })
      )
      window.sessionStorage.setItem = origSetItem
    })

    it('does not throw when sessionStorage.setItem throws', () => {
      const origSetItem = window.sessionStorage.setItem.bind(window.sessionStorage)
      window.sessionStorage.setItem = jest.fn(() => {
        throw new Error('QuotaExceeded')
      })
      expect(() => setLastSearch('key', { x: 1 })).not.toThrow()
      window.sessionStorage.setItem = origSetItem
    })
  })
})
