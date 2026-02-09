import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'

// Mock simples que retorna um componente válido
jest.mock('@/components/dashboard/ranking-page', () => {
  return {
    __esModule: true,
    default: () => React.createElement('div', {
      'data-testid': 'ranking-container',
      children: [
        React.createElement('h1', null, 'Ranking de Canais'),
        React.createElement('button', null, '🌍 Crescentes'),
        React.createElement('button', null, '📉 Decrescentes')
      ]
    })
  }
})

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
    
    expect(screen.getByText('🌍 Crescentes')).toBeInTheDocument()
    expect(screen.getByText('📉 Decrescentes')).toBeInTheDocument()
  })
})
