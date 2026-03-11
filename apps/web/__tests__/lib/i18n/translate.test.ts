/**
 * Tests for i18n translate utilities
 */
import { setLocale, getLocale, translateNicheName, t } from '@/lib/i18n/translate'

describe('translate', () => {
  beforeEach(() => {
    setLocale('pt-BR')
  })

  it('getLocale returns default pt-BR', () => {
    expect(getLocale()).toBe('pt-BR')
  })

  it('setLocale updates and getLocale returns new value', () => {
    setLocale('en')
    expect(getLocale()).toBe('en')
    setLocale('es')
    expect(getLocale()).toBe('es')
    setLocale('pt-BR')
    expect(getLocale()).toBe('pt-BR')
  })

  describe('translateNicheName', () => {
    it('returns trimmed and translated name when given non-empty string', () => {
      expect(translateNicheName('  Tech  ')).toBe('Tech')
      expect(translateNicheName('Gaming')).toBe('Games')
    })

    it('returns empty string when given empty string', () => {
      expect(translateNicheName('')).toBe('')
    })

    it('returns empty string when given whitespace-only', () => {
      expect(translateNicheName('   ')).toBe('')
    })

    it('returns empty string when given null/undefined (falsy)', () => {
      expect(translateNicheName(null as any)).toBe('')
      expect(translateNicheName(undefined as any)).toBe('')
    })
  })

  describe('t', () => {
    it('returns fallback when key is missing', () => {
      expect(t('any.key', 'Fallback text')).toBe('Fallback text')
      expect(t('niche.tech', 'Tech')).toBe('Tech')
    })

    it('returns translation when key exists', () => {
      setLocale('pt-BR')
      expect(t('common.expand', '')).toBe('Expandir')
      expect(t('common.collapse', '')).toBe('Recolher')
      setLocale('en')
      expect(t('common.expand', '')).toBe('Expand')
      expect(t('dashboard.myLaunch.title', '')).toBe('My Launch')
    })
  })
})
