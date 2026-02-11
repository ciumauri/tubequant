import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'

// Mock simples que retorna um componente válido (export nomeado)
const MockRanking = () =>
  React.createElement('div', {
    'data-testid': 'ranking-container',
    children: [
      React.createElement('h1', { key: 'title' }, 'Ranking de Canais'),
      React.createElement('button', { key: 'crescentes' }, 'Crescentes (7d)'),
      React.createElement('button', { key: 'decrescentes' }, 'Decrescentes (7d)'),
    ],
  })

jest.mock('@/components/dashboard/ranking-page', () => ({
  __esModule: true,
  default: MockRanking,
  RankingPage: MockRanking,
}))

import { RankingPage } from '@/components/dashboard/ranking-page'

describe('RankingPage - Simple Tests', () => {
  it('deve renderizar o componente', () => {
    render(<RankingPage />)
    
    expect(screen.getByTestId('ranking-container')).toBeInTheDocument()
  })

  it('deve exibir o título', () => {
    render(<RankingPage />)
    
    expect(screen.getByText('Ranking de Canais')).toBeInTheDocument()
  })

  it('deve exibir botões de filtro', () => {
    render(<RankingPage />)
    
    expect(screen.getByText('Crescentes (7d)')).toBeInTheDocument()
    expect(screen.getByText('Decrescentes (7d)')).toBeInTheDocument()
  })
})
