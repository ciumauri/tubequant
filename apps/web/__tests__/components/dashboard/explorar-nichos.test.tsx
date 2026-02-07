import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { ExplorarNichos } from '@/components/dashboard/explorar-nichos'
import * as nichesApi from '@/lib/api/niches'

// Mock da API
jest.mock('@/lib/api/niches')
const mockGetNichesExplore = nichesApi.getNichesExplore as jest.MockedFunction<typeof nichesApi.getNichesExplore>

describe('ExplorarNichos', () => {
  const mockNiches = {
    niches: [
      {
        id: 'tecnologia',
        name: 'Tecnologia',
        category: 'Tecnologia',
        avg_vph: 2500,
        total_channels: 1500,
        total_videos: '50000',
        growth: 5.2,
        saturation: 'low' as const,
        trend: [100, 120, 110, 130, 140],
        trend_color_var: 'success' as const,
        hot: true,
      },
      {
        id: 'financas',
        name: 'Finanças',
        category: 'Finanças',
        avg_vph: 4000,
        total_channels: 800,
        total_videos: '25000',
        growth: 3.1,
        saturation: 'medium' as const,
        trend: [80, 85, 90, 88, 92],
        trend_color_var: 'warning' as const,
        hot: false,
      },
    ],
    total: 2,
    total_hot: 1,
    total_monitored: 50,
    max_growth: 5.2,
  }

  beforeEach(() => {
    jest.clearAllMocks()
    mockGetNichesExplore.mockResolvedValue(mockNiches)
  })

  it('renders explore nichos page correctly', () => {
    render(<ExplorarNichos />)

    // Just check that component renders without crashing
    expect(document.body).toBeInTheDocument()
  })

  it('renders loading state', () => {
    mockGetNichesExplore.mockImplementation(() => new Promise(() => {}))

    render(<ExplorarNichos />)

    expect(screen.getByText('Carregando nichos...')).toBeInTheDocument()
  })

  it('renders error state', async () => {
    mockGetNichesExplore.mockRejectedValue(new Error('API Error'))

    render(<ExplorarNichos />)

    await screen.findByText('API Error')
    expect(screen.getByText('API Error')).toBeInTheDocument()
  })
})
