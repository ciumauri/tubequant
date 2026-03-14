/**
 * Tests for admin-users API
 */
import { adminListUsers, adminDeleteUser } from '@/lib/api/admin-users'

jest.mock('@/lib/api/config', () => ({ getApiBaseUrl: () => 'http://api.test' }))
jest.mock('@/lib/api/auth', () => ({ getStoredToken: jest.fn() }))

const mockGetStoredToken = require('@/lib/api/auth').getStoredToken as jest.Mock
const mockFetch = jest.fn()

describe('admin-users API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetStoredToken.mockReturnValue('token')
    global.fetch = mockFetch
  })

  describe('adminListUsers', () => {
    it('returns users on success', async () => {
      const payload = {
        items: [
          { id: 'u1', email: 'a@b.com', role: 'USER', subscription_plan: 'free', trial_ends_at: null, created_at: '2024-01-01' },
        ],
        total: 1,
        skip: 0,
        limit: 20,
      }
      mockFetch.mockResolvedValueOnce({ ok: true, status: 200, json: () => Promise.resolve(payload) })
      const result = await adminListUsers({})
      expect(result).toEqual(payload)
      expect(mockFetch).toHaveBeenCalledWith(
        'http://api.test/api/admin/users?',
        expect.objectContaining({
          headers: expect.objectContaining({ Authorization: 'Bearer token' }),
        })
      )
    })

    it('appends skip, limit, role, search_email to query', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: () => Promise.resolve({ items: [], total: 0, skip: 10, limit: 5 }),
      })
      await adminListUsers({ skip: 10, limit: 5, role: 'ADMIN', search_email: 'admin@test.com' })
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('skip=10'),
        expect.any(Object)
      )
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('limit=5'),
        expect.any(Object)
      )
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('role=ADMIN'),
        expect.any(Object)
      )
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('search_email=admin%40test.com'),
        expect.any(Object)
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(adminListUsers({})).rejects.toThrow('Usuário não autenticado')
      expect(mockFetch).not.toHaveBeenCalled()
    })

    it('throws with message from response body when not ok', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 403,
        json: () => Promise.resolve({ detail: 'Forbidden' }),
      })
      await expect(adminListUsers({})).rejects.toThrow('Forbidden')
    })

    it('throws with statusText when not ok and body is not JSON', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 500,
        statusText: 'Internal Server Error',
        json: () => Promise.reject(new Error('Not JSON')),
      })
      await expect(adminListUsers({})).rejects.toThrow('Internal Server Error')
    })
  })

  describe('adminDeleteUser', () => {
    it('succeeds on 204', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, status: 204 })
      await adminDeleteUser('user-123')
      expect(mockFetch).toHaveBeenCalledWith(
        'http://api.test/api/admin/users/user-123',
        expect.objectContaining({ method: 'DELETE' })
      )
    })

    it('throws when no token', async () => {
      mockGetStoredToken.mockReturnValue(null)
      await expect(adminDeleteUser('user-123')).rejects.toThrow('Usuário não autenticado')
    })

    it('throws when not ok', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 404,
        json: () => Promise.resolve({ detail: 'User not found' }),
      })
      await expect(adminDeleteUser('user-123')).rejects.toThrow('User not found')
    })
  })
})
