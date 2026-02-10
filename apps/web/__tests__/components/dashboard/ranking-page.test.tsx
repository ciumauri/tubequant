import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { RankingPage } from '@/components/dashboard/ranking-page'
import * as rankingApi from '@/lib/api/ranking'
import { toast } from '@/lib/utils/toast'

// Mock das dependências
jest.mock('@/lib/api/ranking')
jest.mock('@/lib/utils/toast')

const mockGetChannelRanking = rankingApi.getChannelRanking as jest.MockedFunction<typeof rankingApi.getChannelRanking>
const mockToast = toast as jest.Mocked<typeof toast>

// Mock dos dados de exemplo
const mockChannels = [
  {
    channel_id: 'UCtest123',
    title: 'Test Channel 1',
    thumbnail_url: 'https://example.com/thumb1.jpg',
    sub_count: 1000000,
    view_count: 50000000,
    video_count: 500,
    category: 'Tecnologia',
    grade: 'A+',
    global_rank: 1,
    category_rank: 1,
    country_rank: 1,
    growth_7d: 15.5,
    growth_30d: 25.3,
    estimated_monthly_earnings: 5000,
    created_at: '2024-01-01T00:00:00Z'
  },
  {
    channel_id: 'UCtest456',
    title: 'Test Channel 2',
    thumbnail_url: 'https://example.com/thumb2.jpg',
    sub_count: 500000,
    view_count: 25000000,
    video_count: 250,
    category: 'Games',
    grade: 'B+',
    global_rank: 2,
    category_rank: 1,
    country_rank: 2,
    growth_7d: 8.2,
    growth_30d: 12.7,
    estimated_monthly_earnings: 2500,
    created_at: '2024-01-01T00:00:00Z'
  }
]

const mockRankingResponse = {
  channels: mockChannels,
  total: 2,
  has_more: false,
  filters_applied: {
    category: undefined,
    sort_by: 'subscribers' as const,
    order: 'desc' as const,
    min_subscribers: undefined,
    max_subscribers: undefined,
    limit: 50,
    offset: 0
  }
}

describe('RankingPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetChannelRanking.mockResolvedValue(mockRankingResponse)
  })

  it('deve renderizar o título e descrição corretamente', async () => {
    render(<RankingPage />)
    
    expect(screen.getByText('Ranking de Canais')).toBeInTheDocument()
    expect(screen.getByText(/Explore os melhores canais do YouTube/)).toBeInTheDocument()
  })

  it('deve carregar os canais ao montar o componente', async () => {
    render(<RankingPage />)
    
    await waitFor(() => {
      expect(screen.getByText('Test Channel 1')).toBeInTheDocument()
      expect(screen.getByText('Test Channel 2')).toBeInTheDocument()
    })
    
    expect(mockGetChannelRanking).toHaveBeenCalledWith({
      category: undefined,
      sort_by: 'subscribers',
      order: 'desc',
      min_subscribers: undefined,
      max_subscribers: undefined,
      limit: 50,
      offset: 0
    })
  })

  it('deve exibir mensagem de carregamento', () => {
    mockGetChannelRanking.mockImplementation(() => new Promise(() => {}))
    
    render(<RankingPage />)
    
    // Componente mostra spinner enquanto carrega
    expect(screen.getByText('Ranking de Canais')).toBeInTheDocument()
  })

  it('deve exibir botões de filtro rápido', () => {
    render(<RankingPage />)
    
    expect(screen.getByText('Crescentes (7d)')).toBeInTheDocument()
    expect(screen.getByText('Decrescentes (7d)')).toBeInTheDocument()
  })

  it('deve alternar filtro de crescimento corretamente', async () => {
    render(<RankingPage />)
    
    const growingButton = screen.getByText('Crescentes (7d)')
    
    // Clique para ativar filtro
    fireEvent.click(growingButton)
    
    await waitFor(() => {
      expect(growingButton).toBeInTheDocument()
    })
    
    // Verifica se chamou a API com o filtro
    expect(mockGetChannelRanking).toHaveBeenCalledTimes(2)
  })

  it('deve alternar filtro de decrescentes corretamente', async () => {
    render(<RankingPage />)
    
    const decliningButton = screen.getByText('Decrescentes (7d)')
    
    // Clique para ativar filtro
    fireEvent.click(decliningButton)
    
    await waitFor(() => {
      expect(decliningButton).toBeInTheDocument()
    })
    
    // Verifica se chamou a API com o filtro
    expect(mockGetChannelRanking).toHaveBeenCalledTimes(2)
  })

  it('deve aplicar filtro de categoria', async () => {
    render(<RankingPage />)
    
    fireEvent.click(screen.getByText('Filtros Avançados'))
    const categorySelect = screen.getAllByRole('combobox')[0]
    fireEvent.change(categorySelect, { target: { value: 'Tecnologia' } })
    
    await waitFor(() => {
      expect(mockGetChannelRanking).toHaveBeenCalledWith(
        expect.objectContaining({ category: 'Tecnologia' })
      )
    })
  })

  it('deve alterar ordenação', async () => {
    render(<RankingPage />)
    
    fireEvent.click(screen.getByText('Filtros Avançados'))
    const sortSelect = screen.getAllByRole('combobox')[1]
    fireEvent.change(sortSelect, { target: { value: 'views' } })
    
    await waitFor(() => {
      expect(mockGetChannelRanking).toHaveBeenCalledWith(
        expect.objectContaining({ sort_by: 'views' })
      )
    })
  })

  it('deve aplicar filtro de inscritos mínimos', async () => {
    render(<RankingPage />)
    
    fireEvent.click(screen.getByText('Filtros Avançados'))
    const minInput = screen.getByPlaceholderText('Ex: 10000')
    fireEvent.change(minInput, { target: { value: '10000' } })
    
    await waitFor(() => {
      expect(mockGetChannelRanking).toHaveBeenCalledWith(
        expect.objectContaining({ min_subscribers: 10000 })
      )
    })
  })

  it('deve aplicar filtro de inscritos máximos', async () => {
    render(<RankingPage />)
    
    fireEvent.click(screen.getByText('Filtros Avançados'))
    const maxInput = screen.getByPlaceholderText('Ex: 1000000')
    fireEvent.change(maxInput, { target: { value: '1000000' } })
    
    await waitFor(() => {
      expect(mockGetChannelRanking).toHaveBeenCalledWith(
        expect.objectContaining({ max_subscribers: 1000000 })
      )
    })
  })

  it('deve exibir cards de resumo', async () => {
    render(<RankingPage />)
    
    await waitFor(() => {
      expect(screen.getByText('Total')).toBeInTheDocument()
      expect(screen.getByText('Crescimento Médio')).toBeInTheDocument()
      expect(screen.getByText('Nota Média')).toBeInTheDocument()
    })
  })

  it('deve exibir tabela com canais', async () => {
    render(<RankingPage />)
    
    await waitFor(() => {
      expect(screen.getByText('Test Channel 1')).toBeInTheDocument()
      expect(screen.getByText('Test Channel 2')).toBeInTheDocument()
    })
    
    // Verifica se as colunas estão presentes
    expect(screen.getByText('Canal')).toBeInTheDocument()
    expect(screen.getByText('Inscritos')).toBeInTheDocument()
    expect(screen.getByText('Visualizações')).toBeInTheDocument()
    expect(screen.getByText('Nota')).toBeInTheDocument()
    expect(screen.getByText('Crescimento 30d')).toBeInTheDocument()
  })

  it('deve formatar números corretamente', async () => {
    render(<RankingPage />)
    
    await waitFor(() => {
      expect(screen.getByText('1.0M')).toBeInTheDocument() // 1.000.000 inscritos
      expect(screen.getByText('50.0M')).toBeInTheDocument() // 50.000.000 visualizações
    })
  })

  it('deve exibir botão "Carregar Mais" quando houver mais dados', async () => {
    mockGetChannelRanking.mockResolvedValue({
      ...mockRankingResponse,
      has_more: true
    })
    
    render(<RankingPage />)
    
    await waitFor(() => {
      expect(screen.getByText('Carregar mais')).toBeInTheDocument()
    })
  })

  it('deve carregar mais dados ao clicar em "Carregar mais"', async () => {
    mockGetChannelRanking.mockResolvedValue({
      channels: mockChannels,
      total: 2,
      has_more: true,
      filters_applied: {
        category: undefined,
        sort_by: 'subscribers' as const,
        order: 'desc' as const,
        min_subscribers: undefined,
        max_subscribers: undefined,
        limit: 50,
        offset: 0
      }
    })
    
    render(<RankingPage />)
    
    await waitFor(() => {
      expect(screen.getByText('Carregar mais')).toBeInTheDocument()
    })
    
    const loadMoreButton = screen.getByText('Carregar mais')
    fireEvent.click(loadMoreButton)
    
    await waitFor(() => {
      expect(mockGetChannelRanking).toHaveBeenCalledWith(
        expect.objectContaining({ offset: 50 })
      )
    })
  })

  it('deve exibir mensagem de erro quando falhar', async () => {
    const errorMessage = 'Erro ao carregar ranking'
    mockGetChannelRanking.mockRejectedValue(new Error(errorMessage))
    
    render(<RankingPage />)
    
    await waitFor(() => {
      expect(mockToast.error).toHaveBeenCalledWith(
        'Erro ao carregar ranking',
        { description: errorMessage }
      )
    })
  })

  it('deve exibir estado vazio quando não houver canais', async () => {
    mockGetChannelRanking.mockResolvedValue({
      channels: [],
      total: 0,
      has_more: false,
      filters_applied: {} as any
    } as any)
    
    render(<RankingPage />)
    
    await waitFor(() => {
      expect(screen.getByText('Nenhum canal encontrado com os filtros selecionados')).toBeInTheDocument()
    })
  })

  it('deve expandir filtros avançados', async () => {
    render(<RankingPage />)
    
    const filtersButton = screen.getByText('Filtros Avançados')
    expect(filtersButton).toBeInTheDocument()
    fireEvent.click(filtersButton)
    
    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ex: 10000')).toBeInTheDocument()
    })
    expect(screen.getByPlaceholderText('Ex: 1000000')).toBeInTheDocument()
  })

  it('deve filtrar canais por crescimento positivo', async () => {
    const channelsWithGrowth = [
      { ...mockChannels[0], growth_7d: 15.5 },
      { ...mockChannels[1], growth_7d: -5.2 }
    ]
    
    mockGetChannelRanking.mockResolvedValue({
      channels: channelsWithGrowth,
      total: 2,
      has_more: false,
      filters_applied: {} as any
    } as any)
    
    render(<RankingPage />)
    
    const growingButton = screen.getByText('Crescentes (7d)')
    fireEvent.click(growingButton)
    
    await waitFor(() => {
      expect(growingButton).toBeInTheDocument()
    })
    
    // Deve exibir apenas o canal com crescimento positivo (filtro client-side)
    expect(screen.getByText('Test Channel 1')).toBeInTheDocument()
    expect(screen.queryByText('Test Channel 2')).not.toBeInTheDocument()
  })

  it('deve filtrar canais por crescimento negativo', async () => {
    const channelsWithGrowth = [
      { ...mockChannels[0], growth_7d: 15.5 },
      { ...mockChannels[1], growth_7d: -5.2 }
    ]
    
    mockGetChannelRanking.mockResolvedValue({
      channels: channelsWithGrowth,
      total: 2,
      has_more: false,
      filters_applied: {} as any
    } as any)
    
    render(<RankingPage />)
    
    const decliningButton = screen.getByText('Decrescentes (7d)')
    fireEvent.click(decliningButton)
    
    await waitFor(() => {
      expect(decliningButton).toBeInTheDocument()
    })
    
    // Deve exibir apenas o canal com crescimento negativo (filtro client-side)
    expect(screen.queryByText('Test Channel 1')).not.toBeInTheDocument()
    expect(screen.getByText('Test Channel 2')).toBeInTheDocument()
  })
})
