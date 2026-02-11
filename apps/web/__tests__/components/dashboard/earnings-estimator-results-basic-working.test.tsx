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

  it('displays confidence level', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    expect(screen.getByText('Alta')).toBeInTheDocument()
  })

  it('shows currency', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    expect(screen.getByText('BRL')).toBeInTheDocument()
  })

  it('shows CPM section', () => {
    render(<EarningsEstimatorResults estimate={mockEstimate} />)
    expect(screen.getByText('CPM Utilizado')).toBeInTheDocument()
  })
})
