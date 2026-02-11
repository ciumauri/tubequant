/**
 * Tests for auth API functions
 */
import {
  getStoredToken,
  getStoredUser,
  isAuthenticated,
  login,
  register,
  getCurrentUser,
  logout,
  changePassword,
  exportUserData,
  deleteAccount,
  getGoogleAuthorizationUrl,
  LoginData,
  RegisterData,
  ChangePasswordData,
  DeleteAccountData,
} from '@/lib/api/auth'

// Mock localStorage
const localStorageMock = {
  getItem: jest.fn(),
  setItem: jest.fn(),
  removeItem: jest.fn(),
}

// Mock window object
Object.defineProperty(window, 'localStorage', {
  value: localStorageMock,
  writable: true,
})

// Mock fetch
global.fetch = jest.fn()

describe('auth API', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  describe('getStoredToken', () => {
    it('returns token from localStorage', () => {
      localStorageMock.getItem.mockReturnValue('test-token')
      expect(getStoredToken()).toBe('test-token')
    })

    it('returns null when no token in localStorage', () => {
      localStorageMock.getItem.mockReturnValue(null)
      expect(getStoredToken()).toBeNull()
    })
  })

  describe('getStoredUser', () => {
    it('returns user from localStorage', () => {
      const user = { id: '1', email: 'test@example.com', role: 'user' }
      localStorageMock.getItem.mockReturnValue(JSON.stringify(user))
      expect(getStoredUser()).toEqual(user)
    })

    it('returns null when no user in localStorage', () => {
      localStorageMock.getItem.mockReturnValue(null)
      expect(getStoredUser()).toBeNull()
    })

    it('returns null when localStorage data is invalid JSON', () => {
      localStorageMock.getItem.mockReturnValue('invalid-json')
      expect(getStoredUser()).toBeNull()
    })
  })

  describe('isAuthenticated', () => {
    it('returns true when token exists', () => {
      localStorageMock.getItem.mockReturnValue('test-token')
      expect(isAuthenticated()).toBe(true)
    })

    it('returns false when no token', () => {
      localStorageMock.getItem.mockReturnValue(null)
      expect(isAuthenticated()).toBe(false)
    })
  })

  describe('login', () => {
    const loginData: LoginData = { email: 'test@example.com', password: 'password123' }

    it('successfully logs in and stores data', async () => {
      const mockResponse = {
        access_token: 'test-token',
        refresh_token: 'refresh-token',
        token_type: 'bearer',
        user: { id: '1', email: 'test@example.com', role: 'user' },
      }

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResponse),
      })

      const result = await login(loginData)

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/auth/login'),
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(loginData),
        }
      )
      expect(localStorageMock.setItem).toHaveBeenCalledWith('access_token', 'test-token')
      expect(localStorageMock.setItem).toHaveBeenCalledWith('refresh_token', 'refresh-token')
      expect(localStorageMock.setItem).toHaveBeenCalledWith('user', JSON.stringify(mockResponse.user))
      expect(result).toEqual(mockResponse)
    })

    it('handles login error with detail message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: () => Promise.resolve({ detail: 'Invalid credentials' }),
      })

      await expect(login(loginData)).rejects.toThrow('Invalid credentials')
    })

    it('handles login error with generic message', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 500,
        statusText: 'Internal Server Error',
        json: () => Promise.reject(new Error('JSON parse error')),
      })

      await expect(login(loginData)).rejects.toThrow('Erro 500: Internal Server Error')
    })
  })

  describe('register', () => {
    const registerData: RegisterData = { email: 'test@example.com', password: 'password123' }

    it('successfully registers user', async () => {
      const mockResponse = { id: '1', email: 'test@example.com' }

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResponse),
      })

      const result = await register(registerData)

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/auth/register'),
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(registerData),
        }
      )
      expect(result).toEqual(mockResponse)
    })

    it('handles registration error', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 400,
        json: () => Promise.resolve({ detail: 'Email already exists' }),
      })

      await expect(register(registerData)).rejects.toThrow('Email already exists')
    })
  })

  describe('getCurrentUser', () => {
    it('returns null when no token', async () => {
      localStorageMock.getItem.mockReturnValue(null)
      const result = await getCurrentUser()
      expect(result).toBeNull()
    })

    it('returns user data when token exists', async () => {
      const mockUser = { id: '1', email: 'test@example.com', role: 'user' }
      localStorageMock.getItem.mockReturnValue('test-token')

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockUser),
      })

      const result = await getCurrentUser()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/auth/me'),
        {
          headers: { Authorization: 'Bearer test-token' },
        }
      )
      expect(result).toEqual(mockUser)
    })

    it('returns null when response is not ok', async () => {
      localStorageMock.getItem.mockReturnValue('test-token')

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 401,
      })

      const result = await getCurrentUser()
      expect(result).toBeNull()
    })
  })

  describe('logout', () => {
    it('removes all auth data from localStorage', () => {
      logout()
      expect(localStorageMock.removeItem).toHaveBeenCalledWith('access_token')
      expect(localStorageMock.removeItem).toHaveBeenCalledWith('user')
      expect(localStorageMock.removeItem).toHaveBeenCalledWith('refresh_token')
    })
  })

  describe('changePassword', () => {
    const passwordData: ChangePasswordData = {
      current_password: 'oldpassword',
      new_password: 'newpassword',
    }

    it('successfully changes password', async () => {
      localStorageMock.getItem.mockReturnValue('test-token')

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
      })

      await changePassword(passwordData)

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/auth/me/password'),
        {
          method: 'PATCH',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
          body: JSON.stringify(passwordData),
        }
      )
    })

    it('throws error when no token', async () => {
      localStorageMock.getItem.mockReturnValue(null)
      
      await expect(changePassword(passwordData)).rejects.toThrow('Faça login para alterar a senha')
      
      // Reset mock for other tests
      localStorageMock.getItem.mockReturnValue('test-token')
    })

    it('handles password change error', async () => {
      localStorageMock.getItem.mockReturnValue('test-token')

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
        status: 400,
        json: () => Promise.resolve({ detail: 'Current password is incorrect' }),
      })

      await expect(changePassword(passwordData)).rejects.toThrow('Current password is incorrect')
    })
  })

  describe('exportUserData', () => {
    it('successfully exports user data', async () => {
      localStorageMock.getItem.mockReturnValue('test-token')
      const mockData = { channels: [], videos: [], metrics: [] }

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockData),
      })

      const result = await exportUserData()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/auth/me/export'),
        {
          headers: { Authorization: 'Bearer test-token' },
        }
      )
      expect(result).toEqual(mockData)
    })

    it('throws error when no token', async () => {
      localStorageMock.getItem.mockReturnValue(null)
      
      await expect(exportUserData()).rejects.toThrow('Faça login para exportar dados')
      
      // Reset mock for other tests
      localStorageMock.getItem.mockReturnValue('test-token')
    })
  })

  describe('deleteAccount', () => {
    const deleteData: DeleteAccountData = { password: 'password123', confirm: true }

    it('successfully deletes account', async () => {
      localStorageMock.getItem.mockReturnValue('test-token')

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
      })

      await deleteAccount(deleteData)

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/auth/me'),
        {
          method: 'DELETE',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer test-token',
          },
          body: JSON.stringify(deleteData),
        }
      )
    })

    it('throws error when no token', async () => {
      localStorageMock.getItem.mockReturnValue(null)
      
      await expect(deleteAccount(deleteData)).rejects.toThrow('Faça login para excluir a conta')
      
      // Reset mock for other tests
      localStorageMock.getItem.mockReturnValue('test-token')
    })
  })

  describe('getGoogleAuthorizationUrl', () => {
    it('returns Google authorization URL', async () => {
      const mockUrl = 'https://accounts.google.com/oauth/authorize?client_id=test'

      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ authorization_url: mockUrl }),
      })

      const result = await getGoogleAuthorizationUrl()

      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/auth/google/authorization-url')
      )
      expect(result).toBe(mockUrl)
    })

    it('throws error when response is not ok', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: false,
      })

      await expect(getGoogleAuthorizationUrl()).rejects.toThrow('Não foi possível obter a URL de autorização do Google')
    })

    it('throws error when authorization_url is missing', async () => {
      ;(fetch as jest.Mock).mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({}),
      })

      await expect(getGoogleAuthorizationUrl()).rejects.toThrow('URL de autorização não retornada')
    })
  })
})
