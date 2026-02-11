/**
 * Tests for auth context
 */
import React from 'react'
import { render, screen, waitFor, act } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AuthProvider, useAuth } from '@/lib/contexts/auth-context'
import { login as apiLogin, getStoredUser, getCurrentUser, isAuthenticated, logout as apiLogout } from '@/lib/api/auth'
import { toast } from '@/lib/utils/toast'
import { useRouter } from 'next/navigation'

// Mock dependencies
jest.mock('@/lib/api/auth')
jest.mock('@/lib/utils/toast')
jest.mock('next/navigation')

const mockLogin = apiLogin as jest.MockedFunction<typeof apiLogin>
const mockGetStoredUser = getStoredUser as jest.MockedFunction<typeof getStoredUser>
const mockGetCurrentUser = getCurrentUser as jest.MockedFunction<typeof getCurrentUser>
const mockIsAuthenticated = isAuthenticated as jest.MockedFunction<typeof isAuthenticated>
const mockLogout = apiLogout as jest.MockedFunction<typeof apiLogout>
const mockToast = toast as jest.Mocked<typeof toast>
const mockPush = jest.fn()

jest.mocked(useRouter).mockReturnValue({
  push: mockPush,
} as any)

describe('AuthProvider', () => {
  const mockUser = { id: '1', email: 'test@example.com', role: 'user' }
  const loginData = { email: 'test@example.com', password: 'password123' }

  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('provides auth context with initial loading state', () => {
    mockGetStoredUser.mockReturnValue(null)
    mockIsAuthenticated.mockReturnValue(false)

    render(
      <AuthProvider>
        <div>Test Content</div>
      </AuthProvider>
    )

    expect(screen.getByText('Test Content')).toBeInTheDocument()
  })

  it('loads user from storage on mount when authenticated', async () => {
    mockGetStoredUser.mockReturnValue(mockUser)
    mockIsAuthenticated.mockReturnValue(true)
    mockGetCurrentUser.mockResolvedValue(mockUser)

    const TestComponent = () => {
      const { user, isLoading } = useAuth()
      return (
        <div>
          <div data-testid="user">{user?.email || 'null'}</div>
          <div data-testid="loading">{isLoading.toString()}</div>
        </div>
      )
    }

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('user')).toHaveTextContent('test@example.com')
      expect(screen.getByTestId('loading')).toHaveTextContent('false')
    })

    expect(mockGetStoredUser).toHaveBeenCalled()
    expect(mockGetCurrentUser).toHaveBeenCalled()
  })

  it('handles getCurrentUser error gracefully', async () => {
    mockGetStoredUser.mockReturnValue(mockUser)
    mockIsAuthenticated.mockReturnValue(true)
    mockGetCurrentUser.mockRejectedValue(new Error('API Error'))

    const TestComponent = () => {
      const { user, isLoading } = useAuth()
      return (
        <div>
          <div data-testid="user">{user?.email || 'null'}</div>
          <div data-testid="loading">{isLoading.toString()}</div>
        </div>
      )
    }

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('user')).toHaveTextContent('null')
      expect(screen.getByTestId('loading')).toHaveTextContent('false')
    })
  })

  it('handles getCurrentUser returning null', async () => {
    mockGetStoredUser.mockReturnValue(mockUser)
    mockIsAuthenticated.mockReturnValue(true)
    mockGetCurrentUser.mockResolvedValue(null)

    const TestComponent = () => {
      const { user, isLoading } = useAuth()
      return (
        <div>
          <div data-testid="user">{user?.email || 'null'}</div>
          <div data-testid="loading">{isLoading.toString()}</div>
        </div>
      )
    }

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('user')).toHaveTextContent('null')
      expect(screen.getByTestId('loading')).toHaveTextContent('false')
    })

    expect(mockGetCurrentUser).toHaveBeenCalled()
  })

  it('sets loading to false when not authenticated', async () => {
    mockGetStoredUser.mockReturnValue(null)
    mockIsAuthenticated.mockReturnValue(false)

    const TestComponent = () => {
      const { isLoading } = useAuth()
      return <div data-testid="loading">{isLoading.toString()}</div>
    }

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('loading')).toHaveTextContent('false')
    })
  })

  it('handles login successfully', async () => {
    const authResponse = {
      access_token: 'token',
      token_type: 'bearer',
      user: mockUser,
    }
    mockLogin.mockResolvedValue(authResponse)

    const TestComponent = () => {
      const { login, user } = useAuth()
      return (
        <div>
          <button onClick={() => login(loginData)}>Login</button>
          <div data-testid="user">{user?.email || 'null'}</div>
        </div>
      )
    }

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    const loginButton = screen.getByText('Login')
    await waitFor(() => {
      loginButton.click()
    })

    await waitFor(() => {
      expect(screen.getByTestId('user')).toHaveTextContent('test@example.com')
    })

    expect(mockLogin).toHaveBeenCalledWith(loginData)
    expect(mockToast.success).toHaveBeenCalledWith('Login realizado!', {
      description: 'Bem-vindo, test@example.com',
    })
    expect(mockPush).toHaveBeenCalledWith('/dashboard')
  })

  it('handles logout successfully', () => {
    mockGetStoredUser.mockReturnValue(mockUser)
    mockIsAuthenticated.mockReturnValue(true)

    const TestComponent = () => {
      const { logout, user } = useAuth()
      return (
        <div>
          <button onClick={logout}>Logout</button>
          <div data-testid="user">{user?.email || 'null'}</div>
        </div>
      )
    }

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    const logoutButton = screen.getByText('Logout')
    logoutButton.click()

    expect(mockLogout).toHaveBeenCalled()
    expect(mockToast.info).toHaveBeenCalledWith('Logout realizado')
    expect(mockPush).toHaveBeenCalledWith('/')
  })

  it('handles refreshUser successfully', async () => {
    mockGetCurrentUser.mockResolvedValue(mockUser)

    const TestComponent = () => {
      const { refreshUser, user } = useAuth()
      return (
        <div>
          <button onClick={() => refreshUser()}>Refresh</button>
          <div data-testid="user">{user?.email || 'null'}</div>
        </div>
      )
    }

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    const refreshButton = screen.getByText('Refresh')
    await waitFor(() => {
      refreshButton.click()
    })

    await waitFor(() => {
      expect(screen.getByTestId('user')).toHaveTextContent('test@example.com')
    })

    expect(mockGetCurrentUser).toHaveBeenCalled()
  })

  it('throws error when useAuth is used outside provider', () => {
    const TestComponent = () => {
      try {
        useAuth()
        return <div>No error</div>
      } catch (error) {
        return <div data-testid="error">{(error as Error).message}</div>
      }
    }

    render(<TestComponent />)

    expect(screen.getByTestId('error')).toHaveTextContent('useAuth must be used within AuthProvider')
  })

  it('provides correct context values', () => {
    mockGetStoredUser.mockReturnValue(null)
    mockIsAuthenticated.mockReturnValue(false)

    const TestComponent = () => {
      const { user, isLoading, isAuthenticated, login, logout, refreshUser } = useAuth()
      return (
        <div>
          <div data-testid="user">{user?.email || 'null'}</div>
          <div data-testid="loading">{isLoading.toString()}</div>
          <div data-testid="authenticated">{isAuthenticated.toString()}</div>
          <div data-testid="has-login">{typeof login === 'function' ? 'true' : 'false'}</div>
          <div data-testid="has-logout">{typeof logout === 'function' ? 'true' : 'false'}</div>
          <div data-testid="has-refresh">{typeof refreshUser === 'function' ? 'true' : 'false'}</div>
        </div>
      )
    }

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    expect(screen.getByTestId('user')).toHaveTextContent('null')
    expect(screen.getByTestId('authenticated')).toHaveTextContent('false')
    expect(screen.getByTestId('has-login')).toHaveTextContent('true')
    expect(screen.getByTestId('has-logout')).toHaveTextContent('true')
    expect(screen.getByTestId('has-refresh')).toHaveTextContent('true')
  })
})
