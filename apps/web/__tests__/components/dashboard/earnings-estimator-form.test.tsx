import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { EarningsEstimatorForm } from '@/components/dashboard/earnings-estimator/earnings-estimator-form'
import { toast } from '@/lib/utils/toast'

// Mock do toast
jest.mock('@/lib/utils/toast')

describe('EarningsEstimatorForm', () => {
  const mockSetChannelId = jest.fn()
  const mockSetCountryCode = jest.fn()
  const mockSetPeriod = jest.fn()
  const mockOnEstimate = jest.fn()

  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders form fields correctly', () => {
    render(
      <EarningsEstimatorForm
        channelId=""
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    expect(screen.getByLabelText('ID do Canal do YouTube')).toBeInTheDocument()
    expect(screen.getByLabelText('País')).toBeInTheDocument()
    expect(screen.getByLabelText('Período')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Calcular Estimativa' })).toBeInTheDocument()
  })

  it('validates required fields', async () => {
    render(
      <EarningsEstimatorForm
        channelId=""
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const submitButton = screen.getByRole('button', { name: 'Calcular Estimativa' })
    fireEvent.click(submitButton)

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Por favor, preencha todos os campos obrigatórios')
    })
  })

  it('enables submit button when form is valid', async () => {
    render(
      <EarningsEstimatorForm
        channelId="UCxxxxxxxxxxxxxxxxxxxxxxx"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const submitButton = screen.getByRole('button', { name: 'Calcular Estimativa' })

    await waitFor(() => {
      expect(submitButton).not.toBeDisabled()
    })
  })

  it('submits form with correct data', async () => {
    render(
      <EarningsEstimatorForm
        channelId="UCxxxxxxxxxxxxxxxxxxxxxxx"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const submitButton = screen.getByRole('button', { name: 'Calcular Estimativa' })
    fireEvent.click(submitButton)

    await waitFor(() => {
      expect(mockOnEstimate).toHaveBeenCalled()
    })
  })

  it('validates channel ID format', async () => {
    render(
      <EarningsEstimatorForm
        channelId="invalid"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const submitButton = screen.getByRole('button', { name: 'Calcular Estimativa' })
    fireEvent.click(submitButton)

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('ID do canal inválido')
    })
  })

  it('shows loading state during submission', () => {
    render(
      <EarningsEstimatorForm
        channelId="UCxxxxxxxxxxxxxxxxxxxxxxx"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={true}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const submitButton = screen.getByRole('button', { name: 'Calcular Estimativa' })
    
    // Verifica estado de loading
    expect(screen.getByText('Calculando...')).toBeInTheDocument()
    expect(submitButton).toBeDisabled()
  })

  it('handles different country options', () => {
    render(
      <EarningsEstimatorForm
        channelId="UCxxxxxxxxxxxxxxxxxxxxxxx"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const countrySelect = screen.getByLabelText('País')
    
    // Verifica se as opções principais estão presentes
    expect(screen.getByText('Brasil')).toBeInTheDocument()
    expect(screen.getByText('Estados Unidos')).toBeInTheDocument()
    expect(screen.getByText('Reino Unido')).toBeInTheDocument()
    expect(screen.getByText('Canadá')).toBeInTheDocument()
  })

  it('handles different period options', () => {
    render(
      <EarningsEstimatorForm
        channelId="UCxxxxxxxxxxxxxxxxxxxxxxx"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const periodSelect = screen.getByLabelText('Período')
    
    // Verifica se as opções de período estão presentes
    expect(screen.getByText('Mensal')).toBeInTheDocument()
    expect(screen.getByText('Anual')).toBeInTheDocument()
  })

  it('displays error message when provided', () => {
    render(
      <EarningsEstimatorForm
        channelId="UCxxxxxxxxxxxxxxxxxxxxxxx"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error="Erro de conexão"
        onEstimate={mockOnEstimate}
      />
    )

    expect(screen.getByText('Erro de conexão')).toBeInTheDocument()
  })

  it('updates channel ID when input changes', () => {
    render(
      <EarningsEstimatorForm
        channelId=""
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const channelIdInput = screen.getByLabelText('ID do Canal do YouTube')
    fireEvent.change(channelIdInput, { target: { value: 'UCxxxxxxxxxxxxxxxxxxxxxxx' } })

    expect(mockSetChannelId).toHaveBeenCalledWith('UCxxxxxxxxxxxxxxxxxxxxxxx')
  })

  it('updates country when select changes', () => {
    render(
      <EarningsEstimatorForm
        channelId="UCxxxxxxxxxxxxxxxxxxxxxxx"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const countrySelect = screen.getByLabelText('País')
    fireEvent.change(countrySelect, { target: { value: 'US' } })

    expect(mockSetCountryCode).toHaveBeenCalledWith('US')
  })

  it('updates period when select changes', () => {
    render(
      <EarningsEstimatorForm
        channelId="UCxxxxxxxxxxxxxxxxxxxxxxx"
        setChannelId={mockSetChannelId}
        countryCode="BR"
        setCountryCode={mockSetCountryCode}
        period="monthly"
        setPeriod={mockSetPeriod}
        loading={false}
        error={null}
        onEstimate={mockOnEstimate}
      />
    )

    const periodSelect = screen.getByLabelText('Período')
    fireEvent.change(periodSelect, { target: { value: 'annual' } })

    expect(mockSetPeriod).toHaveBeenCalledWith('annual')
  })
})
