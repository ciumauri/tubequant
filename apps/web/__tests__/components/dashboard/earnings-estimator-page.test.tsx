import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { EarningsEstimatorPage } from '@/components/dashboard/earnings-estimator-page'
import { toast } from '@/lib/utils/toast'

// Mock do toast
jest.mock('@/lib/utils/toast', () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}))

describe('EarningsEstimatorPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders page title and form', () => {
    render(<EarningsEstimatorPage />)

    expect(screen.getByText('Estimativa de Ganhos Avançada')).toBeInTheDocument()
    expect(screen.getByText('ID do Canal do YouTube')).toBeInTheDocument()
    expect(screen.getByText('País')).toBeInTheDocument()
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

  it('submits form successfully and shows results', async () => {
    render(<EarningsEstimatorPage />)

    const channelIdInput = screen.getByLabelText('ID do Canal do YouTube')
    const submitButton = screen.getByRole('button', { name: /calcular/i })

    fireEvent.change(channelIdInput, { target: { value: 'UCtest123' } })
    fireEvent.click(submitButton)

    await waitFor(() => {
      expect(toast.success).toHaveBeenCalledWith('Estimativa calculada com sucesso!')
    })

    expect(screen.getByText('Resultados da Estimativa')).toBeInTheDocument()
  })

  it('changes country and period', () => {
    render(<EarningsEstimatorPage />)

    const countrySelect = screen.getByDisplayValue('Estados Unidos')
    const periodSelect = screen.getByDisplayValue('Mensal')

    fireEvent.change(countrySelect, { target: { value: 'BR' } })
    fireEvent.change(periodSelect, { target: { value: 'annual' } })

    expect(countrySelect).toHaveValue('BR')
    expect(periodSelect).toHaveValue('annual')
  })

  it('shows benchmarks when available', async () => {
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
})
