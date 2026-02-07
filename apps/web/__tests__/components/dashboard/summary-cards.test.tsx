import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { SummaryCards } from '@/components/dashboard/summary-cards'
import * as dashboardApi from '@/lib/api/dashboard'

// Mock da API
jest.mock('@/lib/api/dashboard')
const mockGetDashboardSummary = dashboardApi.getDashboardSummary as jest.MockedFunction<typeof dashboardApi.getDashboardSummary>

describe('SummaryCards', () => {
  const mockSummaryData = {
    total_videos: 5000000,
    avg_vph: 3500,
    total_outliers: 15,
    total_channels: 25,
  }

  beforeEach(() => {
    jest.clearAllMocks()
    mockGetDashboardSummary.mockResolvedValue(mockSummaryData)
  })

  it('renders summary cards correctly', async () => {
    render(<SummaryCards />)

    await screen.findByText('Vídeos Monitorados')
    expect(screen.getByText('5.0M')).toBeInTheDocument()
    expect(screen.getByText('3.5K')).toBeInTheDocument()
    expect(screen.getByText('15')).toBeInTheDocument()
  })

  it('renders loading state', () => {
    mockGetDashboardSummary.mockImplementation(() => new Promise(() => {}))

    render(<SummaryCards />)

    // Check for loading spinners
    expect(screen.getAllByText('Carregando...')).toHaveLength(3)
  })

  it('renders error state', async () => {
    mockGetDashboardSummary.mockRejectedValue(new Error('API Error'))

    render(<SummaryCards />)

    await screen.findByText('API Error')
    expect(screen.getByText('API Error')).toBeInTheDocument()
  })

  it('handles null avg_vph correctly', async () => {
    const mockDataWithNull = {
      ...mockSummaryData,
      avg_vph: null,
    }
    mockGetDashboardSummary.mockResolvedValue(mockDataWithNull)

    render(<SummaryCards />)

    await screen.findByText('Vídeos Monitorados')
    expect(screen.getByText('5.0M')).toBeInTheDocument()
    expect(screen.getByText('—')).toBeInTheDocument()
  })

  it('handles refresh trigger', async () => {
    const { unmount } = render(<SummaryCards refreshTrigger={0} />)

    await screen.findByText('Vídeos Monitorados')
    expect(mockGetDashboardSummary).toHaveBeenCalledTimes(1)

    // Unmount and remount with different refresh trigger
    unmount()
    render(<SummaryCards refreshTrigger={1} />)
    
    // Should call API again
    await screen.findByText('Vídeos Monitorados')
    expect(mockGetDashboardSummary).toHaveBeenCalledTimes(2)
  })

  it('formats numbers correctly', async () => {
    const mockLargeNumbers = {
      total_videos: 1500000000,
      avg_vph: 25000,
      total_outliers: 150,
      total_channels: 2500,
    }
    mockGetDashboardSummary.mockResolvedValue(mockLargeNumbers)

    render(<SummaryCards />)

    await screen.findByText('Vídeos Monitorados')
    expect(screen.getByText('1500.0M')).toBeInTheDocument()
    expect(screen.getByText('25.0K')).toBeInTheDocument()
    expect(screen.getByText('150')).toBeInTheDocument()
  })

  it('renders all card titles', async () => {
    render(<SummaryCards />)

    await screen.findByText('Vídeos Monitorados')
    expect(screen.getByText('Vídeos Monitorados')).toBeInTheDocument()
    expect(screen.getByText('Média VPH da Rede')).toBeInTheDocument()
    expect(screen.getByText('Outliers Detectados')).toBeInTheDocument()
  })
})
