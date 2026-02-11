import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaQuickActions } from '@/components/dashboard/ajuda'

describe('AjudaQuickActions', () => {
  it('renders quick actions section correctly', () => {
    render(<AjudaQuickActions />)

    expect(screen.getByTestId('ajuda-quick-actions')).toBeInTheDocument()
  })

  it('displays all quick action cards', () => {
    render(<AjudaQuickActions />)

    expect(screen.getByText('Começar Agora')).toBeInTheDocument()
    expect(screen.getByText('Tutorial rápido')).toBeInTheDocument()
    expect(screen.getByText('Encontrar Outliers')).toBeInTheDocument()
    expect(screen.getByText('Vídeos virais')).toBeInTheDocument()
    expect(screen.getByText('Calcular Ganhos')).toBeInTheDocument()
    expect(screen.getByText('Projeções')).toBeInTheDocument()
    expect(screen.getByText('Dicas Avançadas')).toBeInTheDocument()
    expect(screen.getByText('Estratégias')).toBeInTheDocument()
  })

  it('displays action titles as headings', () => {
    render(<AjudaQuickActions />)

    const titles = screen.getAllByRole('heading', { level: 3 })
    expect(titles).toHaveLength(4)
    
    titles.forEach(title => {
      expect(title).toHaveClass('text-sm', 'font-semibold', 'text-foreground')
    })
  })

  it('displays subtitles with correct styling', () => {
    render(<AjudaQuickActions />)

    const subtitles = screen.getAllByText(/Tutorial rápido|Vídeos virais|Projeções|Estratégias/)
    subtitles.forEach(subtitle => {
      expect(subtitle).toHaveClass('text-xs', 'text-muted-foreground')
    })
  })

  it('has responsive grid layout', () => {
    render(<AjudaQuickActions />)

    const container = screen.getByTestId('ajuda-quick-actions')
    expect(container).toHaveClass('grid', 'grid-cols-1', 'gap-4', 'md:grid-cols-4')
  })

  it('displays icons for each action', () => {
    render(<AjudaQuickActions />)

    // Verifica se há ícones presentes
    const icons = document.querySelectorAll('[data-lucide]')
    expect(icons.length).toBe(4)
  })

  it('has hover effects on cards', () => {
    render(<AjudaQuickActions />)

    const cards = document.querySelectorAll('.cursor-pointer')
    cards.forEach(card => {
      expect(card).toHaveClass('transition-shadow', 'hover:shadow-md')
    })
  })
})
