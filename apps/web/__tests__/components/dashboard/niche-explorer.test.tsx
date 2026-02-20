import React from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { NicheExplorer } from '@/components/dashboard/niche-explorer'
import * as dashboardApi from '@/lib/api/dashboard'

jest.mock('@/lib/api/dashboard')
jest.mock('@/lib/utils/toast', () => ({ toast: { error: jest.fn() } }))

const mockGetScrapedNiches = dashboardApi.getScrapedNiches as jest.MockedFunction<typeof dashboardApi.getScrapedNiches>

describe('NicheExplorer', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetScrapedNiches.mockResolvedValue([])
  })

  it('shows loading then title', async () => {
    render(<NicheExplorer />)
    expect(screen.getByText('Explorador de Nichos')).toBeInTheDocument()
    await waitFor(() => {
      expect(mockGetScrapedNiches).toHaveBeenCalled()
    })
  })

  it('renders filters card', async () => {
    render(<NicheExplorer />)
    expect(screen.getByText('Filtros')).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/Ex: Music, Gaming/)).toBeInTheDocument()
  })

  it('renders niches list when data returned', async () => {
    mockGetScrapedNiches.mockResolvedValue([
      { source: 'Gaming', video_count: 100, is_subniche: false },
      { source: 'Music', video_count: 50, is_subniche: false },
    ])
    render(<NicheExplorer />)
    await waitFor(() => {
      expect(screen.getByText('Gaming')).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(screen.getByText('Music')).toBeInTheDocument()
    })
  })
})
