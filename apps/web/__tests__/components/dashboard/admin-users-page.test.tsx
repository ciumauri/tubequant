import React from 'react'
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AdminUsersPage } from '@/components/dashboard/admin-users-page'
import * as adminApi from '@/lib/api/admin-users'

jest.mock('@/lib/api/admin-users')
jest.mock('@/lib/utils/toast', () => ({
  toast: { success: jest.fn(), error: jest.fn() },
}))

const mockListUsers = adminApi.adminListUsers as jest.MockedFunction<typeof adminApi.adminListUsers>
const mockDeleteUser = adminApi.adminDeleteUser as jest.MockedFunction<typeof adminApi.adminDeleteUser>

const mockUsers = [
  {
    id: 'u1',
    email: 'user1@test.com',
    role: 'USER' as const,
    subscription_plan: 'free',
    trial_ends_at: null,
    trial_active: false,
    billing_sessions_total: 2,
    billing_fulfilled_count: 1,
    last_fulfilled_payment_at: '2025-06-01T12:00:00Z',
    created_at: '2024-01-15T10:00:00Z',
  },
  {
    id: 'u2',
    email: 'admin@test.com',
    role: 'ADMIN' as const,
    subscription_plan: 'pro',
    trial_ends_at: null,
    trial_active: false,
    billing_sessions_total: 0,
    billing_fulfilled_count: 0,
    last_fulfilled_payment_at: null,
    created_at: '2024-01-01T00:00:00Z',
  },
]

describe('AdminUsersPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockListUsers.mockResolvedValue({ items: [], total: 0, skip: 0, limit: 20 })
  })

  it('renders page title and filter UI', async () => {
    render(<AdminUsersPage />)
    await waitFor(() => expect(mockListUsers).toHaveBeenCalled())
    expect(screen.getByText('Lista de usuários')).toBeInTheDocument()
    expect(screen.getByLabelText(/Buscar por email/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/usuario@email.com/i)).toBeInTheDocument()
  })

  it('shows loading then empty state', async () => {
    render(<AdminUsersPage />)
    await waitFor(() => expect(mockListUsers).toHaveBeenCalled())
    await waitFor(() => {
      expect(screen.getByText('Nenhum usuário encontrado.')).toBeInTheDocument()
    })
  })

  it('shows user list when API returns users', async () => {
    mockListUsers.mockResolvedValue({ items: mockUsers, total: 2, skip: 0, limit: 20 })
    render(<AdminUsersPage />)
    await waitFor(() => expect(screen.getByText('user1@test.com')).toBeInTheDocument())
    expect(screen.getByText('admin@test.com')).toBeInTheDocument()
    expect(screen.getByText('Usuário')).toBeInTheDocument()
    expect(screen.getByText('Administrador')).toBeInTheDocument()
    expect(screen.getByText('free')).toBeInTheDocument()
    expect(screen.getByText(/Pro/i)).toBeInTheDocument()
    expect(screen.getByText(/1 ok · 2 sessões/i)).toBeInTheDocument()
  })

  it('renders role filter with combobox', async () => {
    mockListUsers.mockResolvedValue({ items: mockUsers, total: 2, skip: 0, limit: 20 })
    render(<AdminUsersPage />)
    await waitFor(() => expect(mockListUsers).toHaveBeenCalled())
    expect(screen.getByRole('combobox')).toBeInTheDocument()
    expect(screen.getByText('Papel')).toBeInTheDocument()
  })

  it('opens delete dialog when Excluir clicked on user row', async () => {
    mockListUsers.mockResolvedValue({ items: mockUsers, total: 2, skip: 0, limit: 20 })
    render(<AdminUsersPage />)
    await waitFor(() => expect(screen.getByText('user1@test.com')).toBeInTheDocument())
    const deleteBtn = screen.getByTitle(/Excluir \(desativar conta\)/i)
    fireEvent.click(deleteBtn)
    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })
    expect(screen.getByText('Excluir usuário')).toBeInTheDocument()
    expect(screen.getByText(/Desativar "user1@test.com"/)).toBeInTheDocument()
  })

  it('closes delete dialog when Cancelar clicked', async () => {
    mockListUsers.mockResolvedValue({ items: mockUsers, total: 2, skip: 0, limit: 20 })
    render(<AdminUsersPage />)
    await waitFor(() => expect(screen.getByText('user1@test.com')).toBeInTheDocument())
    fireEvent.click(screen.getByTitle(/Excluir/i))
    await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: /Cancelar/i }))
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    })
  })

  it('calls adminDeleteUser and reloads when Excluir confirmed', async () => {
    mockListUsers
      .mockResolvedValueOnce({ items: mockUsers, total: 2, skip: 0, limit: 20 })
      .mockResolvedValueOnce({ items: [], total: 0, skip: 0, limit: 20 })
    mockDeleteUser.mockResolvedValue(undefined)
    render(<AdminUsersPage />)
    await waitFor(() => expect(screen.getByText('user1@test.com')).toBeInTheDocument())
    fireEvent.click(screen.getByTitle(/Excluir/i))
    await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument())
    const dialog = screen.getByRole('dialog')
    fireEvent.click(within(dialog).getByRole('button', { name: /^Excluir$/i }))
    await waitFor(() => {
      expect(mockDeleteUser).toHaveBeenCalledWith('u1')
    })
    await waitFor(() => {
      expect(mockListUsers).toHaveBeenCalledTimes(2)
    })
  })

  it('shows pagination when total > limit', async () => {
    const many = Array.from({ length: 25 }, (_, i) => ({
      ...mockUsers[0],
      id: `u${i}`,
      email: `user${i}@test.com`,
      trial_active: false,
      billing_sessions_total: 0,
      billing_fulfilled_count: 0,
      last_fulfilled_payment_at: null,
    }))
    mockListUsers.mockResolvedValue({ items: many.slice(0, 20), total: 25, skip: 0, limit: 20 })
    render(<AdminUsersPage />)
    await waitFor(() => expect(screen.getByText('user0@test.com')).toBeInTheDocument())
    expect(screen.getByText(/25 usuário\(s\) · página 1 de 2/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Próxima/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Anterior/i })).toBeInTheDocument()
  })

  it('paginates to next page when Próxima clicked', async () => {
    mockListUsers
      .mockResolvedValueOnce({ items: mockUsers, total: 25, skip: 0, limit: 20 })
      .mockResolvedValueOnce({ items: [mockUsers[0]], total: 25, skip: 20, limit: 20 })
    render(<AdminUsersPage />)
    await waitFor(() => expect(screen.getByText('user1@test.com')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: /Próxima/i }))
    await waitFor(() => {
      expect(mockListUsers).toHaveBeenCalledWith(expect.objectContaining({ skip: 20 }))
    })
  })

  it('does not show delete button for ADMIN user', async () => {
    mockListUsers.mockResolvedValue({ items: [mockUsers[1]], total: 1, skip: 0, limit: 20 })
    render(<AdminUsersPage />)
    await waitFor(() => expect(screen.getByText('admin@test.com')).toBeInTheDocument())
    expect(screen.queryByTitle(/Excluir/i)).not.toBeInTheDocument()
  })
})
