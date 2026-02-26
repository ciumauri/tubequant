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

  it('renders results title', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    expect(screen.getByText('Resultados da Estimativa')).toBeInTheDocument()
  })

  it('displays formatted earnings in USD format (en-US)', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    // formatEarningsCurrency usa 'en-US' então sempre formata como USD
    expect(screen.getAllByText('$1,500.50')).toHaveLength(2)
  })

  it('displays formatted views in US format', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    // formatEarningsNumber usa 'en-US' então usa separador de vírgula
    expect(screen.getByText('50,000')).toBeInTheDocument()
  })

  it('displays confidence level', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    expect(screen.getByText('Alta')).toBeInTheDocument()
  })

  it('shows period labels correctly', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    expect(screen.getByText(/Ganhos (Mensais|Mensal) \(Média\)/)).toBeInTheDocument()
    expect(screen.getByText(/Views estimadas por Mês/)).toBeInTheDocument()
  })

  it('shows currency field', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    expect(screen.getByText('BRL')).toBeInTheDocument()
  })
})
