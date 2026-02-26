import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { EarningsEstimatorPage } from '@/components/dashboard/earnings-estimator'
import { toast } from '@/lib/utils/toast'

// Mock do toast
jest.mock('@/lib/utils/toast', () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}))

const mockFetch = jest.fn()
beforeAll(() => {
  global.fetch = mockFetch as unknown as typeof fetch
})
const estimateResponse = {
  channel_id: 'UCtest123',
  period_days: 30,
  estimated_monthly_views: 100000,
  earnings_monthly: { min_usd: 100, avg_usd: 150, max_usd: 200 },
  earnings_annual: { min_usd: 1200, avg_usd: 1800, max_usd: 2400 },
  cpm: { min: 1, avg: 1.5, max: 2 },
  confidence: 'high',
}

beforeEach(() => {
  mockFetch.mockReset()
  mockFetch.mockImplementation((url: string | URL) => {
    const u = typeof url === 'string' ? url : url.toString()
    if (u.includes('benchmarks')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ benchmarks: {} }) })
    }
    if (u.includes('estimate')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(estimateResponse),
      })
    }
    return Promise.reject(new Error('Unexpected URL: ' + u))
  })
})
afterAll(() => {
  delete (global as unknown as { fetch?: unknown }).fetch
})

describe('EarningsEstimatorPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders page title and form', () => {
    render(<EarningsEstimatorPage />)

    expect(screen.getByText('Configurar Estimativa')).toBeInTheDocument()
    expect(screen.getByText('ID do Canal do YouTube')).toBeInTheDocument()
    expect(screen.getByText('Período')).toBeInTheDocument()
  })

  it('shows error when submitting empty channel ID', async () => {
    render(<EarningsEstimatorPage />)

    const submitButton = screen.getByRole('button', { name: /calcular/i })
    fireEvent.click(submitButton)

    await waitFor(() => {
      expect(screen.getByText('ID do canal é obrigatório')).toBeInTheDocument()
    })
  })

  it('shows error when channel ID is not valid format', async () => {
    render(<EarningsEstimatorPage />)

    const channelIdInput = screen.getByLabelText('ID do Canal do YouTube')
    fireEvent.change(channelIdInput, { target: { value: 'not-a-valid-id' } })
    fireEvent.click(screen.getByRole('button', { name: /calcular/i }))

    await waitFor(() => {
      expect(screen.getByText(/Informe o ID do canal \(UC\.\.\.\) ou a URL do canal do YouTube/)).toBeInTheDocument()
    })
  })

  it('submits form successfully and shows results', async () => {
    const validChannelId = 'UCxxxxxxxxxxxxxxxxxxxxxx' // UC + 22 chars for validation
    render(<EarningsEstimatorPage />)

    const channelIdInput = screen.getByLabelText('ID do Canal do YouTube')
    const submitButton = screen.getByRole('button', { name: /calcular/i })

    fireEvent.change(channelIdInput, { target: { value: validChannelId } })
    fireEvent.click(submitButton)

    expect(await screen.findByText('Resultados da Estimativa', { timeout: 5000 })).toBeInTheDocument()
    expect(toast.success).toHaveBeenCalledWith('Estimativa calculada com sucesso!')
  })

  it('changes period', () => {
    render(<EarningsEstimatorPage />)

    const periodSelect = screen.getByDisplayValue('Mensal')
    fireEvent.change(periodSelect, { target: { value: 'annual' } })

    expect(periodSelect).toHaveValue('annual')
  })

  it('shows benchmarks when available', async () => {
    mockFetch.mockImplementation((url: string | URL) => {
      const u = typeof url === 'string' ? url : url.toString()
      if (u.includes('/api/earnings/benchmarks')) {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              benchmarks: {
                financas: { countries: [], cpm_min: 10, cpm_max: 30, cpm_global_avg: 20 },
                tecnologia: { countries: [], cpm_min: 8, cpm_max: 25, cpm_global_avg: 15 },
              },
            }),
        })
      }
      if (u.includes('/api/earnings/estimate')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ channel_id: 'UCx', period_days: 30, estimated_monthly_views: 0, earnings_monthly: { min_usd: 0, avg_usd: 0, max_usd: 0 }, earnings_annual: { min_usd: 0, avg_usd: 0, max_usd: 0 }, cpm: { min: 0, avg: 0, max: 0 }, confidence: 'low' }) })
      }
      return Promise.reject(new Error('Unexpected URL: ' + u))
    })

    render(<EarningsEstimatorPage />)

    await waitFor(() => {
      expect(screen.getByText('financas')).toBeInTheDocument()
      expect(screen.getByText('tecnologia')).toBeInTheDocument()
    })
  })

  it('does not show results initially', () => {
    render(<EarningsEstimatorPage />)

    expect(screen.queryByText('Resultados da Estimativa')).not.toBeInTheDocument()
  })

  it('shows error and toast when estimate API fails', async () => {
    const validChannelId = 'UCxxxxxxxxxxxxxxxxxxxxxx' // UC + 22 chars
    mockFetch.mockImplementation((url: string | URL) => {
      const u = typeof url === 'string' ? url : url.toString()
      if (u.includes('benchmarks')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ benchmarks: {} }) })
      }
      if (u.includes('estimate')) {
        return Promise.resolve({ ok: false, text: () => Promise.resolve('Server error') })
      }
      return Promise.reject(new Error('Unexpected URL: ' + u))
    })
    render(<EarningsEstimatorPage />)

    await waitFor(() => expect(screen.getByText('Configurar Estimativa')).toBeInTheDocument())

    const channelIdInput = screen.getByLabelText('ID do Canal do YouTube')
    fireEvent.change(channelIdInput, { target: { value: validChannelId } })
    fireEvent.click(screen.getByRole('button', { name: /calcular/i }))

    await waitFor(() => {
      expect(screen.getByText(/Server error/)).toBeInTheDocument()
    })
    expect(toast.error).toHaveBeenCalledWith('Server error')
  })

  it('handles benchmarks load error and keeps empty benchmarks', async () => {
    const consoleSpy = jest.spyOn(console, 'error').mockImplementation(() => {})
    mockFetch.mockImplementation(() => Promise.reject(new Error('Network error')))
    render(<EarningsEstimatorPage />)

    await waitFor(() => {
      expect(screen.getByText('Configurar Estimativa')).toBeInTheDocument()
    })
    expect(screen.queryByText('financas')).not.toBeInTheDocument()
    consoleSpy.mockRestore()
  })
})
