import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaTips } from '@/components/dashboard/ajuda'

describe('AjudaTips', () => {
  it('renders tips section correctly', () => {
    render(<AjudaTips />)

    expect(screen.getByText('Dicas Rápidas')).toBeInTheDocument()
  })

  it('displays all tip titles', () => {
    render(<AjudaTips />)

    expect(screen.getByText('Monitore Diariamente')).toBeInTheDocument()
    expect(screen.getByText('Analise Padrões')).toBeInTheDocument()
    expect(screen.getByText('Compare Períodos')).toBeInTheDocument()
    expect(screen.getByText('Teste Hipóteses')).toBeInTheDocument()
  })

  it('displays all tip descriptions', () => {
    render(<AjudaTips />)

    expect(screen.getByText('Outliers aparecem rapidamente. Verifique o dashboard todos os dias.')).toBeInTheDocument()
    expect(screen.getByText('Procure similaridades entre vídeos que viralizam.')).toBeInTheDocument()
    expect(screen.getByText('Veja a evolução ao longo do tempo.')).toBeInTheDocument()
    expect(screen.getByText('Use aprendizados em novos vídeos.')).toBeInTheDocument()
  })

  it('displays tips in a grid', () => {
    render(<AjudaTips />)

    // Verifica se há 4 dicas renderizadas
    const tipContainers = screen.getAllByText(/Monitore Diariamente|Analise Padrões|Compare Períodos|Teste Hipóteses/)
    expect(tipContainers.length).toBe(4)
  })

  it('has correct typography for titles', () => {
    render(<AjudaTips />)

    const titles = screen.getAllByRole('heading', { level: 4 })
    titles.forEach(title => {
      expect(title).toHaveClass('font-semibold', 'text-foreground')
    })
  })

  it('has correct typography for descriptions', () => {
    render(<AjudaTips />)

    const descriptions = screen.getAllByText(/Outliers aparecem|Procure similaridades|Veja a evolução|Use aprendizados/)
    descriptions.forEach(description => {
      expect(description).toHaveClass('text-sm', 'text-foreground-subtle')
    })
  })

  it('has proper spacing between tips', () => {
    render(<AjudaTips />)

    const grid = document.querySelector('.grid.grid-cols-1.gap-4')
    expect(grid).toBeInTheDocument()
    expect(grid).toHaveClass('gap-4', 'md:grid-cols-2')
  })
})
