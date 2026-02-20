import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaQuickActions } from '@/components/dashboard/ajuda/ajuda-quick-actions'

describe('AjudaQuickActions', () => {
  it('renders all four action cards', () => {
    render(<AjudaQuickActions />)
    expect(screen.getByText('Começar Agora')).toBeInTheDocument()
    expect(screen.getByText('Encontrar Outliers')).toBeInTheDocument()
    expect(screen.getByText('Calcular Ganhos')).toBeInTheDocument()
    expect(screen.getByText('Dicas Avançadas')).toBeInTheDocument()
  })

  it('renders subtitles', () => {
    render(<AjudaQuickActions />)
    expect(screen.getByText('Tutorial rápido')).toBeInTheDocument()
    expect(screen.getByText('Vídeos virais')).toBeInTheDocument()
  })

  it('has data-slot ajuda-quick-actions', () => {
    const { container } = render(<AjudaQuickActions />)
    expect(container.querySelector('[data-slot="ajuda-quick-actions"]')).toBeInTheDocument()
  })
})
