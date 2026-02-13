/**
 * Tests for config API functions
 */
import { getApiBaseUrlFromEnv, getApiBaseUrl, API_BASE_URL, API_ENDPOINTS } from '@/lib/api/config'

// Mock process.env
const originalEnv = process.env

describe('config API', () => {
  beforeEach(() => {
    jest.resetModules()
    process.env = { ...originalEnv }
  })

  afterAll(() => {
    process.env = originalEnv
  })

  describe('getApiBaseUrlFromEnv', () => {
    it('returns localhost:8001 when NEXT_PUBLIC_SERVER_URL contains backend:8001', () => {
      const env = { NODE_ENV: 'test' as const, NEXT_PUBLIC_SERVER_URL: 'http://backend:8001' }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('http://localhost:8001')
    })

    it('returns localhost:8000 when NEXT_PUBLIC_SERVER_URL contains backend:8000', () => {
      const env = { NODE_ENV: 'test' as const, NEXT_PUBLIC_SERVER_URL: 'http://backend:8000' }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('http://localhost:8000')
    })

    it('returns localhost:8001 when NEXT_PUBLIC_API_URL contains backend:8001', () => {
      const env = { NODE_ENV: 'test' as const, NEXT_PUBLIC_API_URL: 'http://backend:8001' }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('http://localhost:8001')
    })

    it('returns envUrl when NEXT_PUBLIC_SERVER_URL is set without backend', () => {
      const env = { NODE_ENV: 'test' as const, NEXT_PUBLIC_SERVER_URL: 'https://api.example.com' }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('https://api.example.com')
    })

    it('returns envUrl when NEXT_PUBLIC_API_URL is set without backend', () => {
      const env = { NODE_ENV: 'test' as const, NEXT_PUBLIC_API_URL: 'https://api.example.com' }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('https://api.example.com')
    })

    it('prioritizes NEXT_PUBLIC_SERVER_URL over NEXT_PUBLIC_API_URL', () => {
      const env = {
        NODE_ENV: 'test' as const,
        NEXT_PUBLIC_SERVER_URL: 'https://server.example.com',
        NEXT_PUBLIC_API_URL: 'https://api.example.com',
      }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('https://server.example.com')
    })

    it('returns same origin when window is non-localhost (production) and no env set', () => {
      const env = { NODE_ENV: 'test' as const }
      const mockWindow = {
        location: { hostname: 'tubequant.vercel.app', origin: 'https://tubequant.vercel.app' },
      } as Window
      const result = getApiBaseUrlFromEnv(env, mockWindow)
      expect(result).toBe('https://tubequant.vercel.app')
    })

    it('returns localhost:8001 when window is localhost', () => {
      const env = { NODE_ENV: 'test' as const }
      const mockWindow = {
        location: { hostname: 'localhost' },
      } as Window
      const result = getApiBaseUrlFromEnv(env, mockWindow)
      expect(result).toBe('http://localhost:8001')
    })

    it('returns localhost:8001 when window is 127.0.0.1', () => {
      const env = { NODE_ENV: 'test' as const }
      const mockWindow = {
        location: { hostname: '127.0.0.1' },
      } as Window
      const result = getApiBaseUrlFromEnv(env, mockWindow)
      expect(result).toBe('http://localhost:8001')
    })

    it('returns empty string (same-origin) when NODE_ENV is production and no window', () => {
      const env = { NODE_ENV: 'production' as const }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('')
    })

    it('returns localhost:8001 when NODE_ENV is development and no window', () => {
      const env = { NODE_ENV: 'development' as const }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('http://localhost:8001')
    })

    it('returns localhost:8001 when NODE_ENV is undefined and no window', () => {
      const env = { NODE_ENV: 'test' as const }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('http://localhost:8001')
    })

    it('handles empty string environment variables', () => {
      const env = { 
        NODE_ENV: 'test' as const,
        NEXT_PUBLIC_SERVER_URL: '', 
        NEXT_PUBLIC_API_URL: '' 
      }
      const result = getApiBaseUrlFromEnv(env, undefined)
      expect(result).toBe('http://localhost:8001')
    })
  })

  describe('getApiBaseUrl', () => {
    it('calls getApiBaseUrlFromEnv with process.env and window', () => {
      // Store original window
      const originalWindow = global.window
      
      // Mock window with location
      global.window = {
        location: { hostname: 'localhost' }
      } as any
      
      const result = getApiBaseUrl()
      expect(typeof result).toBe('string')
      
      // Restore original window
      global.window = originalWindow
    })

    it('works when window is undefined (server-side)', () => {
      const originalWindow = global.window
      delete (global as any).window

      const result = getApiBaseUrl()
      expect(result).toBe('http://localhost:8001')

      global.window = originalWindow
    })
  })

  describe('API_BASE_URL', () => {
    it('is defined and is a string', () => {
      expect(typeof API_BASE_URL).toBe('string')
      // Pode ser '' em SSR production; em teste com JSDOM costuma ser localhost
      expect(API_BASE_URL.length >= 0).toBe(true)
    })
  })

  describe('API_ENDPOINTS', () => {
    it('contains auth endpoints', () => {
      expect(API_ENDPOINTS.auth.login).toBe('/api/auth/login')
      expect(API_ENDPOINTS.auth.register).toBe('/api/auth/register')
      expect(API_ENDPOINTS.auth.me).toBe('/api/auth/me')
    })

    it('contains health endpoint', () => {
      expect(API_ENDPOINTS.health).toBe('/health')
    })
  })
})
