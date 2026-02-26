import React from 'react'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AdminScrapersPage } from '@/components/dashboard/admin-scrapers-page'
import * as adminScrapersApi from '@/lib/api/admin-scrapers'

jest.mock('@/lib/api/admin-scrapers')
jest.mock('@/lib/utils/toast', () => ({ toast: { success: jest.fn(), error: jest.fn(), info: jest.fn() } }))

const mockGetScrapersStatus = adminScrapersApi.getScrapersStatus as jest.MockedFunction<typeof adminScrapersApi.getScrapersStatus>
const mockGetScraperRuns = adminScrapersApi.getScraperRuns as jest.MockedFunction<typeof adminScrapersApi.getScraperRuns>
const mockRunScraperNow = adminScrapersApi.runScraperNow as jest.MockedFunction<typeof adminScrapersApi.runScraperNow>

describe('AdminScrapersPage', () => {
  const statusList = [
    {
      name: 'youtube_trending',
      interval_days: 1,
      last_run_at: '2024-01-15T10:00:00Z',
      enabled: true,
      next_run_at: '2024-01-16T10:00:00Z',
    },
  ]

  beforeEach(() => {
    jest.clearAllMocks()
    mockGetScrapersStatus.mockResolvedValue(statusList)
    mockGetScraperRuns.mockResolvedValue([])
  })

  it('shows loading state initially', () => {
    mockGetScrapersStatus.mockImplementation(() => new Promise(() => {}))
    render(<AdminScrapersPage />)
    expect(screen.getByText('Carregando...')).toBeInTheDocument()
  })

  it('renders title and scrapers after load', async () => {
    render(<AdminScrapersPage />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Atualizar/i })).toBeInTheDocument()
    })
    expect(screen.getByText('youtube_trending')).toBeInTheDocument()
  })

  it('calls loadStatus when Atualizar is clicked', async () => {
    render(<AdminScrapersPage />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Atualizar/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Atualizar/i }))
    await waitFor(() => {
      expect(mockGetScrapersStatus).toHaveBeenCalledTimes(2)
    })
  })

  it('calls runScraperNow when Executar is clicked', async () => {
    mockRunScraperNow.mockResolvedValue({
      scraper_name: 'youtube_trending',
      executed: true,
      status: 'success',
      items_collected: 10,
      message: 'Done',
      started_at: '',
      finished_at: '',
    })
    render(<AdminScrapersPage />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Atualizar/i })).toBeInTheDocument()
    })
    const runButton = screen.getByRole('button', { name: /Executar agora/i })
    fireEvent.click(runButton)
    await waitFor(() => {
      expect(mockRunScraperNow).toHaveBeenCalledWith('youtube_trending')
    })
  })
})
