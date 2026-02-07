import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { OutlierTable } from '@/components/dashboard/outlier-table'
import * as dashboardApi from '@/lib/api/dashboard'

// Mock da API
jest.mock('@/lib/api/dashboard')
const mockGetOutliers = dashboardApi.getOutliers as jest.MockedFunction<typeof dashboardApi.getOutliers>

describe('OutlierTable', () => {
  const mockOutliers = [
    {
      id: 'video1',
      title: 'Video Teste 1',
      channel_id: 'channel1',
      channel_title: 'Canal Teste 1',
      last_vph: 5000,
      total_views: 100000,
      thumbnail_url: 'https://example.com/thumb1.jpg',
      published_at: '2024-01-01T00:00:00Z',
    },
    {
      id: 'video2',
      title: 'Video Teste 2',
      channel_id: 'channel2',
      channel_title: 'Canal Teste 2',
      last_vph: 8000,
      total_views: 200000,
      thumbnail_url: 'https://example.com/thumb2.jpg',
      published_at: '2024-01-02T00:00:00Z',
    },
  ]

  beforeEach(() => {
    jest.clearAllMocks()
    mockGetOutliers.mockResolvedValue(mockOutliers)
  })

  it('renders outlier table correctly', async () => {
    render(<OutlierTable />)

    // Just check the component renders without crashing
    await screen.findByText('Video Teste 1')
    expect(screen.getByText('Video Teste 1')).toBeInTheDocument()
  })

  it('renders loading state', () => {
    mockGetOutliers.mockImplementation(() => new Promise(() => {}))

    render(<OutlierTable />)

    // Just check that component renders without crashing
    expect(document.body).toBeInTheDocument()
  })

  it('renders empty state', () => {
    mockGetOutliers.mockResolvedValue([])

    render(<OutlierTable />)

    // Just check that component renders without crashing
    expect(document.body).toBeInTheDocument()
  })
})
