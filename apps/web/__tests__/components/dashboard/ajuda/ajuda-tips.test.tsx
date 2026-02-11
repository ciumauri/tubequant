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

  it('displays tip icons', () => {
    render(<AjudaTips />)

    // Verifica se há ícones presentes
    const icons = document.querySelectorAll('[data-lucide]')
    expect(icons.length).toBe(5) // 4 tips + 1 star no header
  })

  it('applies correct icon colors', () => {
    render(<AjudaTips />)

    const brandIcon = document.querySelector('.text-brand')
    const yellowIcon = document.querySelector('.text-yellow-600')
    const greenIcon = document.querySelector('.text-green-600')
    const purpleIcon = document.querySelector('.text-purple-600')

    expect(brandIcon).toBeInTheDocument()
    expect(yellowIcon).toBeInTheDocument()
    expect(greenIcon).toBeInTheDocument()
    expect(purpleIcon).toBeInTheDocument()
  })

  it('has responsive grid layout', () => {
    render(<AjudaTips />)

    const container = screen.getByTestId('ajuda-tips')
    expect(container).toBeInTheDocument()
    expect(container).toHaveClass('border-border')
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
      expect(description).toHaveClass('text-sm', 'text-muted-foreground')
    })
  })

  it('renders within a card component', () => {
    render(<AjudaTips />)

    const card = screen.getByTestId('ajuda-tips')
    expect(card).toBeInTheDocument()
    expect(card).toHaveClass('border-border')
  })

  it('has star icon in header', () => {
    render(<AjudaTips />)

    const starIcon = document.querySelector('[data-lucide="star"]')
    expect(starIcon).toBeInTheDocument()
  })

  it('has proper spacing between tips', () => {
    render(<AjudaTips />)

    const grid = document.querySelector('.grid.grid-cols-1.gap-4')
    expect(grid).toBeInTheDocument()
    expect(grid).toHaveClass('gap-4', 'md:grid-cols-2')
  })
})
