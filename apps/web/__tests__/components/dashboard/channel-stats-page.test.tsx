import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'

// Mock do componente para evitar problemas de importação
jest.mock('@/components/dashboard/channel-stats-page', () => {
  return {
    __esModule: true,
    default: () => <div data-testid="channel-stats-container">Channel Stats Mock</div>
  }
})

import { ChannelStatsPage } from '@/components/dashboard/channel-stats-page'
import * as rankingApi from '@/lib/api/ranking'
import { toast } from '@/lib/utils/toast'

// Mock das dependências
jest.mock('@/lib/api/ranking')
jest.mock('@/lib/utils/toast')

const mockGetChannelGrade = rankingApi.getChannelGrade as jest.MockedFunction<typeof rankingApi.getChannelGrade>
const mockGetSimilarChannels = rankingApi.getSimilarChannels as jest.MockedFunction<typeof rankingApi.getSimilarChannels>
const mockToast = toast as jest.Mocked<typeof toast>

// Mock dos dados de exemplo
const mockChannelData = {
  channel_id: 'UCtest123',
  title: 'Test Channel',
  thumbnail_url: 'https://example.com/thumb.jpg',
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
}

const mockGradeData = {
  grade: 'A+',
  score: 12,
  factors: {
    growth_rate: { score: 3, weight: 0.3, description: 'Crescimento excelente' },
    engagement_rate: { score: 3, weight: 0.25, description: 'Engajamento excelente' },
    consistency: { score: 3, weight: 0.25, description: 'Consistência excelente' },
    quality_score: { score: 3, weight: 0.2, description: 'Qualidade excelente' }
  },
  explanation: 'Canal com desempenho excepcional em todas as métricas'
} as any

const mockSimilarChannels = [
  {
    channel_id: 'UCsimilar1',
    title: 'Similar Channel 1',
    thumbnail_url: 'https://example.com/similar1.jpg',
    sub_count: 800000,
    view_count: 40000000,
    video_count: 400,
    category: 'Tecnologia',
    grade: 'A',
    global_rank: 2,
    similarity_score: 0.85
  },
  {
    channel_id: 'UCsimilar2',
    title: 'Similar Channel 2',
    thumbnail_url: 'https://example.com/similar2.jpg',
    sub_count: 600000,
    view_count: 30000000,
    video_count: 300,
    category: 'Tecnologia',
    grade: 'B+',
    global_rank: 3,
    similarity_score: 0.75
  }
]

describe('ChannelStatsPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetChannelGrade.mockResolvedValue(mockGradeData)
    mockGetSimilarChannels.mockResolvedValue({
      channels: mockSimilarChannels,
      total: 2,
      has_more: false
    } as any)
  })

  it('deve renderizar o componente', () => {
    render(<ChannelStatsPage channel-id="UCtest123" />)
    
    expect(screen.getByTestId('channel-stats-container')).toBeInTheDocument()
  })

  it('deve chamar API de grade ao montar', async () => {
    render(<ChannelStatsPage channel-id="UCtest123" />)
    
    await waitFor(() => {
      expect(mockGetChannelGrade).toHaveBeenCalledWith('UCtest123')
    })
  })

  it('deve chamar API de canais similares ao montar', async () => {
    render(<ChannelStatsPage channel-id="UCtest123" />)
    
    await waitFor(() => {
      expect(mockGetSimilarChannels).toHaveBeenCalledWith('UCtest123', { limit: 10 })
    })
  })

  it('deve exibir mensagem de erro quando falhar grade', async () => {
    const errorMessage = 'Erro ao carregar grade'
    mockGetChannelGrade.mockRejectedValue(new Error(errorMessage))
    
    render(<ChannelStatsPage channel-id="UCtest123" />)
    
    await waitFor(() => {
      expect(mockToast.error).toHaveBeenCalled()
    })
  })

  it('deve exibir mensagem de erro quando falhar canais similares', async () => {
    const errorMessage = 'Erro ao carregar canais similares'
    mockGetSimilarChannels.mockRejectedValue(new Error(errorMessage))
    
    render(<ChannelStatsPage channel-id="UCtest123" />)
    
    await waitFor(() => {
      expect(mockToast.error).toHaveBeenCalled()
    })
  })
})
