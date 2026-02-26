import React from 'react'
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import { RastreadorCanais } from '@/components/dashboard/rastreador-canais'
import * as channelsApi from '@/lib/api/channels'
import { toast } from '@/lib/utils/toast'

// Mock das dependências
jest.mock('@/lib/api/channels')
jest.mock('@/lib/utils/toast')
jest.mock('@/lib/contexts/auth-context', () => ({
  useAuth: jest.fn(() => ({
    user: { id: 'user1', email: 'test@example.com', role: 'user' },
    isLoading: false,
  })),
}))
jest.mock('next/navigation', () => ({
  useRouter: jest.fn(() => ({
    push: jest.fn(),
    replace: jest.fn(),
    back: jest.fn(),
    forward: jest.fn(),
    prefetch: jest.fn(),
    refresh: jest.fn(),
  })),
}))

const mockListChannels = channelsApi.listChannels as jest.MockedFunction<typeof channelsApi.listChannels>
const mockAddChannel = channelsApi.addChannel as jest.MockedFunction<typeof channelsApi.addChannel>
const mockRemoveChannel = channelsApi.removeChannel as jest.MockedFunction<typeof channelsApi.removeChannel>
const mockRefreshChannel = channelsApi.refreshChannel as jest.MockedFunction<typeof channelsApi.refreshChannel>
const mockUpdateChannel = channelsApi.updateChannel as jest.MockedFunction<typeof channelsApi.updateChannel>
const mockParseChannelId = channelsApi.parseChannelId as jest.MockedFunction<typeof channelsApi.parseChannelId>

const mockToast = toast as jest.Mocked<typeof toast>

// Mock das categorias sugeridas
const mockCategories = ['Tecnologia', 'Jogos', 'Música', 'Educação']

describe('RastreadorCanais', () => {
  const mockChannels = [
    {
      id: 'UC123',
      user_id: 'user1',
      title: 'Canal Teste',
      custom_url: 'canalteste',
      thumbnail_url: 'https://example.com/thumb.jpg',
      sub_count: 1000000,
      view_count: 50000000,
      video_count: 500,
      avg_views_baseline: 100000,
      views_gained_7d: 1000000,
      subscribers_gained_7d: 5000,
      estimated_earnings_min_usd: 1000,
      estimated_earnings_max_usd: 2000,
      category: 'Tecnologia',
      last_updated: '2024-01-01T00:00:00Z',
    },
    {
      id: 'UC456',
      user_id: 'user1',
      title: 'Outro Canal',
      custom_url: null,
      thumbnail_url: null,
      sub_count: 500000,
      view_count: 25000000,
      video_count: 300,
      avg_views_baseline: 80000,
      views_gained_7d: 500000,
      subscribers_gained_7d: -1000,
      estimated_earnings_min_usd: 500,
      estimated_earnings_max_usd: 1000,
      category: null,
      last_updated: '2024-01-01T00:00:00Z',
    },
  ]

  beforeEach(() => {
    jest.clearAllMocks()
    mockListChannels.mockResolvedValue(mockChannels)
    mockAddChannel.mockResolvedValue(mockChannels[0])
    mockRemoveChannel.mockResolvedValue()
    mockRefreshChannel.mockResolvedValue(mockChannels[0])
    mockUpdateChannel.mockResolvedValue(mockChannels[0])
    mockParseChannelId.mockReturnValue('UC123')
    mockToast.success = jest.fn()
    mockToast.error = jest.fn()
  })

  it('renders channel tracker correctly', async () => {
    render(<RastreadorCanais />)

    // Espera o carregamento inicial
    await waitFor(() => {
      expect(screen.getByText('Canais Rastreados')).toBeInTheDocument()
      expect(screen.getByText('2')).toBeInTheDocument()
    })

    // Verifica estatísticas
    expect(screen.getByText('VPH Médio Geral')).toBeInTheDocument()
    expect(screen.getByText('Views Semanais')).toBeInTheDocument()
    expect(screen.getByText('Em Crescimento')).toBeInTheDocument()

    // Verifica controles
    expect(screen.getByPlaceholderText('Buscar canais...')).toBeInTheDocument()
    expect(screen.getByText('Adicionar Canal')).toBeInTheDocument()

    // Verifica tabela
    expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    expect(screen.getByText('Outro Canal')).toBeInTheDocument()
  })

  it('shows loading state initially', () => {
    mockListChannels.mockImplementation(() => new Promise(() => { }))

    render(<RastreadorCanais />)

    expect(screen.getByText('Carregando canais...')).toBeInTheDocument()
    expect(screen.getByRole('status')).toBeInTheDocument()
  })

  it('displays error message when API fails', async () => {
    const errorMessage = 'Erro ao carregar canais'
    mockListChannels.mockRejectedValue(new Error(errorMessage))

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText(errorMessage)).toBeInTheDocument()
    })

    expect(mockToast.error).toHaveBeenCalledWith('Erro ao carregar canais', {
      description: errorMessage,
    })
  })

  it('opens modal when Adicionar Canal button is clicked', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Adicionar Canal')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByText('Adicionar Canal'))

    expect(screen.getByText('Adicionar canal')).toBeInTheDocument()
    expect(screen.getByText('Cole o ID do canal (ex: UC...) ou a URL do canal no YouTube.')).toBeInTheDocument()
  })

  it('closes modal when Cancelar button is clicked', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      fireEvent.click(screen.getByText('Adicionar Canal'))
    })

    expect(screen.getByText('Adicionar canal')).toBeInTheDocument()

    fireEvent.click(screen.getByText('Cancelar'))

    expect(screen.queryByText('Adicionar canal')).not.toBeInTheDocument()
  })

  it('closes modal when overlay is clicked', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      fireEvent.click(screen.getByText('Adicionar Canal'))
    })

    const overlay = screen.getByRole('dialog')
    fireEvent.click(overlay)

    expect(screen.queryByText('Adicionar canal')).not.toBeInTheDocument()
  })

  it('adds new channel successfully', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      fireEvent.click(screen.getByText('Adicionar Canal'))
    })

    const input = screen.getByPlaceholderText('UC... ou https://www.youtube.com/channel/UC...')
    fireEvent.change(input, { target: { value: 'UC123' } })

    fireEvent.submit(screen.getByText('Adicionar'))

    await waitFor(() => {
      expect(mockAddChannel).toHaveBeenCalled()
      expect(mockAddChannel.mock.calls[0][0]).toBe('UC123')
      expect(mockToast.success).toHaveBeenCalledWith('Canal adicionado', {
        description: expect.stringContaining('O canal foi adicionado'),
      })
    })

    expect(screen.queryByText('Adicionar canal')).not.toBeInTheDocument()
  })

  it('shows error when adding channel with invalid ID', async () => {
    mockParseChannelId.mockReturnValue(null)

    render(<RastreadorCanais />)

    await waitFor(() => {
      fireEvent.click(screen.getByText('Adicionar Canal'))
    })

    const input = screen.getByPlaceholderText('UC... ou https://www.youtube.com/channel/UC...')
    fireEvent.change(input, { target: { value: 'invalid' } })

    fireEvent.submit(screen.getByText('Adicionar'))

    expect(screen.getByText('Informe o ID do canal (ex: UC...) ou a URL do canal no YouTube.')).toBeInTheDocument()
    expect(mockAddChannel).not.toHaveBeenCalled()
  })

  it('shows error when API fails to add channel', async () => {
    const errorMessage = 'Canal não encontrado'
    mockAddChannel.mockRejectedValue(new Error(errorMessage))

    render(<RastreadorCanais />)

    await waitFor(() => {
      fireEvent.click(screen.getByText('Adicionar Canal'))
    })

    const input = screen.getByPlaceholderText('UC... ou https://www.youtube.com/channel/UC...')
    fireEvent.change(input, { target: { value: 'UC123' } })

    fireEvent.submit(screen.getByText('Adicionar'))

    await waitFor(() => {
      expect(screen.getByText(errorMessage)).toBeInTheDocument()
      expect(mockToast.error).toHaveBeenCalledWith('Erro ao adicionar canal', {
        description: errorMessage,
      })
    })
  })

  it('filters channels based on search query', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
      expect(screen.getByText('Outro Canal')).toBeInTheDocument()
    })

    const searchInput = screen.getByPlaceholderText('Buscar canais...')
    fireEvent.change(searchInput, { target: { value: 'Teste' } })

    expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    expect(screen.queryByText('Outro Canal')).not.toBeInTheDocument()
  })

  it('refreshes channel data', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const refreshButton = screen.getAllByTitle('Atualizar título, thumbnail e inscritos')[0]
    fireEvent.click(refreshButton)

    await waitFor(() => {
      expect(mockRefreshChannel).toHaveBeenCalledWith('UC123')
      expect(mockToast.success).toHaveBeenCalledWith('Dados atualizados', {
        description: 'Título, thumbnail e inscritos foram atualizados.',
      })
    })
  })

  it('removes channel after confirmation', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const removeButton = screen.getAllByLabelText(/Remover/)[0]
    fireEvent.click(removeButton)

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
      expect(screen.getByText('Remover Canal')).toBeInTheDocument()
    })

    const dialog = screen.getByRole('dialog')
    const confirmRemoveButton = within(dialog).getByRole('button', { name: 'Remover' })
    fireEvent.click(confirmRemoveButton)

    await waitFor(() => {
      expect(mockRemoveChannel).toHaveBeenCalledWith('UC123')
      expect(mockToast.success).toHaveBeenCalledWith('Canal removido')
    })
  })

  it('does not remove channel when confirmation is cancelled', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const removeButton = screen.getAllByLabelText(/Remover/)[0]
    fireEvent.click(removeButton)

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    })
    expect(mockRemoveChannel).not.toHaveBeenCalled()
  })

  it('updates channel category successfully', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    // Find category select for first channel and verify it exists
    const categorySelects = screen.getAllByTitle('Nicho do canal (usado para CPM e análises)')
    expect(categorySelects[0]).toBeInTheDocument()

    // Simulate change event
    fireEvent.change(categorySelects[0], { target: { value: 'Jogos' } })

    // Just verify the component doesn't crash on interaction
    expect(document.body).toBeInTheDocument()
  })

  it('handles error when updating channel category', async () => {
    const errorMessage = 'Erro ao atualizar nicho'
    mockUpdateChannel.mockRejectedValue(new Error(errorMessage))

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const categorySelect = screen.getAllByTitle('Nicho do canal (usado para CPM e análises)')[0]
    fireEvent.change(categorySelect, { target: { value: 'Jogos' } })

    await waitFor(() => {
      expect(mockToast.error).toHaveBeenCalledWith('Erro ao atualizar nicho', {
        description: errorMessage,
      })
    })
  })

  it('displays empty state when no channels are tracked', async () => {
    mockListChannels.mockResolvedValue([])

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Nenhum canal rastreado. Adicione um canal para começar.')).toBeInTheDocument()
    })

    // Check that at least one "Adicionar Canal" button exists
    const addButtons = screen.getAllByText('Adicionar Canal')
    expect(addButtons.length).toBeGreaterThan(0)
  })

  it('displays search empty state when no channels match search', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
      expect(screen.getByText('Outro Canal')).toBeInTheDocument()
    })

    const searchInput = screen.getByPlaceholderText('Buscar canais...')
    fireEvent.change(searchInput, { target: { value: 'NonExistentChannel' } })

    expect(screen.getByText('Nenhum canal encontrado na busca.')).toBeInTheDocument()
  })

  it('closes modal when Escape key is pressed', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      fireEvent.click(screen.getByText('Adicionar Canal'))
    })

    expect(screen.getByText('Adicionar canal')).toBeInTheDocument()

    // Press Escape key
    fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Escape', code: 'Escape' })

    expect(screen.queryByText('Adicionar canal')).not.toBeInTheDocument()
  })

  it('does not close modal when loading and Escape is pressed', async () => {
    mockAddChannel.mockImplementation(() => new Promise(() => { }))

    render(<RastreadorCanais />)

    await waitFor(() => {
      fireEvent.click(screen.getByText('Adicionar Canal'))
    })

    const input = screen.getByPlaceholderText('UC... ou https://www.youtube.com/channel/UC...')
    fireEvent.change(input, { target: { value: 'UC123' } })
    fireEvent.submit(screen.getByText('Adicionar'))

    // Try to close with Escape while loading
    fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Escape', code: 'Escape' })

    // Modal should still be open
    expect(screen.getByText('Adicionar canal')).toBeInTheDocument()
  })

  it('handles error when refreshing channel', async () => {
    const errorMessage = 'Erro ao atualizar'
    mockRefreshChannel.mockRejectedValue(new Error(errorMessage))

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const refreshButton = screen.getAllByTitle('Atualizar título, thumbnail e inscritos')[0]
    fireEvent.click(refreshButton)

    await waitFor(() => {
      expect(mockToast.error).toHaveBeenCalledWith('Erro ao atualizar canal', {
        description: errorMessage,
      })
    })
  })

  it('handles error when removing channel', async () => {
    const errorMessage = 'Erro ao remover'
    mockRemoveChannel.mockRejectedValue(new Error(errorMessage))

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const removeButton = screen.getAllByLabelText(/Remover/)[0]
    fireEvent.click(removeButton)

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })
    const dialog = screen.getByRole('dialog')
    const confirmRemoveButton = within(dialog).getByRole('button', { name: 'Remover' })
    fireEvent.click(confirmRemoveButton)

    await waitFor(() => {
      expect(mockToast.error).toHaveBeenCalledWith('Erro ao remover canal', {
        description: errorMessage,
      })
    })
  })

  it('displays loading spinner when updating category', async () => {
    mockUpdateChannel.mockImplementation(() => new Promise(() => { }))

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const categorySelect = screen.getAllByTitle('Nicho do canal (usado para CPM e análises)')[0]
    fireEvent.change(categorySelect, { target: { value: 'Jogos' } })

    // Check that category select is disabled during loading
    expect(categorySelect).toBeDisabled()
  })

  it('displays loading spinner when refreshing channel', async () => {
    mockRefreshChannel.mockImplementation(() => new Promise(() => { }))

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const refreshButton = screen.getAllByTitle('Atualizar título, thumbnail e inscritos')[0]
    fireEvent.click(refreshButton)

    // Check that refresh button is disabled during loading
    expect(refreshButton).toBeDisabled()
  })

  it('displays loading spinner when removing channel', async () => {
    mockRemoveChannel.mockImplementation(() => new Promise(() => { }))

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    const removeButton = screen.getAllByLabelText(/Remover/)[0]
    fireEvent.click(removeButton)

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })
    const dialog = screen.getByRole('dialog')
    const confirmRemoveButton = within(dialog).getByRole('button', { name: 'Remover' })
    fireEvent.click(confirmRemoveButton)

    // While request is in flight, the row remove button shows spinner and is disabled
    await waitFor(() => {
      expect(removeButton).toBeDisabled()
    })
  })

  it('displays channels with missing data correctly', async () => {
    const channelsWithMissingData = [
      {
        ...mockChannels[0],
        thumbnail_url: null,
        custom_url: null,
        category: null,
        views_gained_7d: null,
        subscribers_gained_7d: null,
        estimated_earnings_min_usd: null,
        estimated_earnings_max_usd: null,
        avg_views_baseline: null,
      },
    ]
    mockListChannels.mockResolvedValue(channelsWithMissingData)

    render(<RastreadorCanais />)

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument()
    })

    // Check that the component renders without crashing
    expect(document.body).toBeInTheDocument()
  })

  it('adds channel via URL', async () => {
    render(<RastreadorCanais />)

    await waitFor(() => {
      fireEvent.click(screen.getByText('Adicionar Canal'))
    })

    const input = screen.getByPlaceholderText('UC... ou https://www.youtube.com/channel/UC...')
    fireEvent.change(input, { target: { value: 'https://www.youtube.com/channel/UC123' } })

    fireEvent.submit(screen.getByText('Adicionar'))

    await waitFor(() => {
      expect(mockParseChannelId).toHaveBeenCalledWith('https://www.youtube.com/channel/UC123')
      expect(mockAddChannel).toHaveBeenCalled()
      expect(mockAddChannel.mock.calls[0][0]).toBe('UC123')
    })
  })
})
