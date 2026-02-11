import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { EarningsEstimatorResults } from '@/components/dashboard/earnings-estimator/earnings-estimator-results'
import type { EarningsEstimate } from '@/components/dashboard/earnings-estimator/types'

describe('EarningsEstimatorResults', () => {
  const mockEstimate: EarningsEstimate = {
    channel_id: 'UCxxxxxxxxxxxxxxxxxxxxxxx',
    period: 'monthly',
    currency: 'BRL',
    estimated_views: 50000,
    earnings: {
      min_usd: 1000,
      avg_usd: 1500.50,
      max_usd: 2000
    },
    cpm: {
      min: 20,
      avg: 30.01,
      max: 40
    },
    confidence: 'high',
    last_updated: '2024-01-01T00:00:00Z'
  }

  it('renders results correctly', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('Resultados da Estimativa')).toBeInTheDocument()
    expect(screen.getByText('Receitas Médias')).toBeInTheDocument()
    expect(screen.getByText('Visualizações Estimadas')).toBeInTheDocument()
    expect(screen.getByText('Nível de Confiança')).toBeInTheDocument()
  })

  it('displays formatted earnings', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('R$ 1.500,50')).toBeInTheDocument()
  })

  it('displays formatted views', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('50.000')).toBeInTheDocument()
  })

  it('displays confidence level', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('Alta')).toBeInTheDocument()
  })

  it('shows detailed breakdown section', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('Detalhamento de Receitas')).toBeInTheDocument()
    expect(screen.getByText('Receita por 1.000 visualizações')).toBeInTheDocument()
  })

  it('displays CPM calculation', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('R$ 30,01')).toBeInTheDocument()
  })

  it('shows min and max earnings', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('Mínimo:')).toBeInTheDocument()
    expect(screen.getByText('Máximo:')).toBeInTheDocument()
  })

  it('displays currency information', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('BRL')).toBeInTheDocument()
  })

  it('shows CPM section', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)

    expect(screen.getByText('CPM Utilizado')).toBeInTheDocument()
    expect(screen.getByText('Mínimo')).toBeInTheDocument()
    expect(screen.getByText('Médio')).toBeInTheDocument()
    expect(screen.getByText('Máximo')).toBeInTheDocument()
  })
})
