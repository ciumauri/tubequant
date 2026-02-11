import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { EarningsEstimatorPage } from '@/components/dashboard/earnings-estimator-page'
import { toast } from '@/lib/utils/toast'

// Mock do toast
jest.mock('@/lib/utils/toast')

describe('EarningsEstimatorPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders the earnings estimator form', () => {
    render(<EarningsEstimatorPage />)

    expect(screen.getByText('Earnings Estimator')).toBeInTheDocument()
    expect(screen.getByText('Estimativa de receitas para canais do YouTube')).toBeInTheDocument()
    
    // Verifica campos do formulário
    expect(screen.getByLabelText('ID do Canal')).toBeInTheDocument()
    expect(screen.getByLabelText('País')).toBeInTheDocument()
    expect(screen.getByLabelText('Período')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Calcular Estimativa' })).toBeInTheDocument()
  })

  it('shows validation errors when form is submitted without required fields', async () => {
    render(<EarningsEstimatorPage />)

    const calculateButton = screen.getByRole('button', { name: 'Calcular Estimativa' })
    fireEvent.click(calculateButton)

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Por favor, preencha todos os campos obrigatórios')
    })
  })

  it('enables calculate button when all fields are filled', async () => {
    render(<EarningsEstimatorPage />)

    const channelIdInput = screen.getByLabelText('ID do Canal')
    const countrySelect = screen.getByLabelText('País')
    const periodSelect = screen.getByLabelText('Período')
    const calculateButton = screen.getByRole('button', { name: 'Calcular Estimativa' })

    // Preenche os campos
    fireEvent.change(channelIdInput, { target: { value: 'UCxxxxxxxxxxxxxxxxxxxxxxx' } })
    fireEvent.change(countrySelect, { target: { value: 'BR' } })
    fireEvent.change(periodSelect, { target: { value: '30' } })

    await waitFor(() => {
      expect(calculateButton).not.toBeDisabled()
    })
  })

  it('calculates earnings estimate when form is submitted', async () => {
    render(<EarningsEstimatorPage />)

    const channelIdInput = screen.getByLabelText('ID do Canal')
    const countrySelect = screen.getByLabelText('País')
    const periodSelect = screen.getByLabelText('Período')
    const calculateButton = screen.getByRole('button', { name: 'Calcular Estimativa' })

    // Preenche o formulário
    fireEvent.change(channelIdInput, { target: { value: 'UCxxxxxxxxxxxxxxxxxxxxxxx' } })
    fireEvent.change(countrySelect, { target: { value: 'BR' } })
    fireEvent.change(periodSelect, { target: { value: '30' } })

    // Submete o formulário
    fireEvent.click(calculateButton)

    await waitFor(() => {
      expect(screen.getByText('Resultados da Estimativa')).toBeInTheDocument()
    })

    // Verifica se os resultados são exibidos
    expect(screen.getByText(/Receita Média/)).toBeInTheDocument()
    expect(screen.getByText(/Visualizações Estimadas/)).toBeInTheDocument()
    expect(screen.getByText(/Nível de Confiança/)).toBeInTheDocument()
  })

  it('displays CPM benchmarks section', () => {
    render(<EarningsEstimatorPage />)

    expect(screen.getByText('Benchmarks de CPM')).toBeInTheDocument()
    expect(screen.getByText(/Brasil/)).toBeInTheDocument()
    expect(screen.getByText(/Estados Unidos/)).toBeInTheDocument()
    expect(screen.getByText(/Reino Unido/)).toBeInTheDocument()
  })

  it('shows detailed earnings breakdown', async () => {
    render(<EarningsEstimatorPage />)

    const channelIdInput = screen.getByLabelText('ID do Canal')
    const countrySelect = screen.getByLabelText('País')
    const periodSelect = screen.getByLabelText('Período')
    const calculateButton = screen.getByRole('button', { name: 'Calcular Estimativa' })

    // Preenche e submete o formulário
    fireEvent.change(channelIdInput, { target: { value: 'UCxxxxxxxxxxxxxxxxxxxxxxx' } })
    fireEvent.change(countrySelect, { target: { value: 'BR' } })
    fireEvent.change(periodSelect, { target: { value: '30' } })
    fireEvent.click(calculateButton)

    await waitFor(() => {
      expect(screen.getByText('Detalhamento de Receitas')).toBeInTheDocument()
    })

    // Verifica se o detalhamento é exibido
    expect(screen.getByText(/Receita por 1.000 visualizações/)).toBeInTheDocument()
    expect(screen.getByText(/Receita Mínima/)).toBeInTheDocument()
    expect(screen.getByText(/Receita Máxima/)).toBeInTheDocument()
  })

  it('handles different countries correctly', async () => {
    render(<EarningsEstimatorPage />)

    const channelIdInput = screen.getByLabelText('ID do Canal')
    const countrySelect = screen.getByLabelText('País')
    const periodSelect = screen.getByLabelText('Período')
    const calculateButton = screen.getByRole('button', { name: 'Calcular Estimativa' })

    // Testa com diferentes países
    const countries = ['BR', 'US', 'GB']
    
    for (const country of countries) {
      fireEvent.change(channelIdInput, { target: { value: 'UCxxxxxxxxxxxxxxxxxxxxxxx' } })
      fireEvent.change(countrySelect, { target: { value: country } })
      fireEvent.change(periodSelect, { target: { value: '30' } })
      fireEvent.click(calculateButton)

      await waitFor(() => {
        expect(screen.getByText('Resultados da Estimativa')).toBeInTheDocument()
      })

      // Limpa para o próximo teste
      fireEvent.change(channelIdInput, { target: { value: '' } })
    }
  })

  it('handles different periods correctly', async () => {
    render(<EarningsEstimatorPage />)

    const channelIdInput = screen.getByLabelText('ID do Canal')
    const countrySelect = screen.getByLabelText('País')
    const periodSelect = screen.getByLabelText('Período')
    const calculateButton = screen.getByRole('button', { name: 'Calcular Estimativa' })

    // Testa com diferentes períodos
    const periods = ['7', '30', '90']
    
    for (const period of periods) {
      fireEvent.change(channelIdInput, { target: { value: 'UCxxxxxxxxxxxxxxxxxxxxxxx' } })
      fireEvent.change(countrySelect, { target: { value: 'BR' } })
      fireEvent.change(periodSelect, { target: { value: period } })
      fireEvent.click(calculateButton)

      await waitFor(() => {
        expect(screen.getByText('Resultados da Estimativa')).toBeInTheDocument()
      })

      // Limpa para o próximo teste
      fireEvent.change(channelIdInput, { target: { value: '' } })
    }
  })
})
