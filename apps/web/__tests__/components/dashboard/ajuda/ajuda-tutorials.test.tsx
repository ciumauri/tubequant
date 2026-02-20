import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaTutorials } from '@/components/dashboard/ajuda/ajuda-tutorials'

describe('AjudaTutorials', () => {
  it('renders section title', () => {
    render(<AjudaTutorials />)
    expect(screen.getByText('Tutoriais Guiados')).toBeInTheDocument()
  })

  it('renders all four tutorial cards', () => {
    render(<AjudaTutorials />)
    expect(screen.getByText('Primeiros Passos')).toBeInTheDocument()
    expect(screen.getByText('Encontrando Outliers')).toBeInTheDocument()
    expect(screen.getByText('Calculando Ganhos')).toBeInTheDocument()
    expect(screen.getByText('Análise Comparativa')).toBeInTheDocument()
  })

  it('renders Começar Tutorial buttons', () => {
    render(<AjudaTutorials />)
    const buttons = screen.getAllByRole('button', { name: /Começar Tutorial/i })
    expect(buttons).toHaveLength(4)
  })

  it('has data-slot ajuda-tutorials', () => {
    const { container } = render(<AjudaTutorials />)
    expect(container.querySelector('[data-slot="ajuda-tutorials"]')).toBeInTheDocument()
  })
})
