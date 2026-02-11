import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { EarningsEstimatorForm } from '@/components/dashboard/earnings-estimator/earnings-estimator-form'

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

  it('shows loading state', () => {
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

    expect(screen.getByText('Calculando...')).toBeInTheDocument()
    const button = screen.getByRole('button', { name: /calculando/i })
    expect(button).toBeDisabled()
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

  it('calls onEstimate when button is clicked', () => {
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

    expect(mockOnEstimate).toHaveBeenCalled()
  })

  it('shows country options', () => {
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

    expect(screen.getByText('Brasil')).toBeInTheDocument()
    expect(screen.getByText('Estados Unidos')).toBeInTheDocument()
    expect(screen.getByText('Reino Unido')).toBeInTheDocument()
  })

  it('shows period options', () => {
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

    expect(screen.getByText('Mensal')).toBeInTheDocument()
    expect(screen.getByText('Anual')).toBeInTheDocument()
  })
})
