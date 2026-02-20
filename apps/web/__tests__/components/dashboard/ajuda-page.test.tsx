import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaPage } from '@/components/dashboard/ajuda-page'

describe('AjudaPage', () => {
  it('renders main sections', () => {
    render(<AjudaPage />)
    expect(screen.getByText('Central de Ajuda')).toBeInTheDocument()
    expect(screen.getByText('Busca Rápida')).toBeInTheDocument()
    expect(screen.getByText('Perguntas Frequentes')).toBeInTheDocument()
    expect(screen.getByText('Tutoriais Guiados')).toBeInTheDocument()
  })

  it('has data-slot ajuda-page', () => {
    const { container } = render(<AjudaPage />)
    expect(container.querySelector('[data-slot="ajuda-page"]')).toBeInTheDocument()
  })

  it('filters FAQ when search term is typed', () => {
    render(<AjudaPage />)
    const input = screen.getByPlaceholderText(/Digite sua dúvida ou palavra-chave/)
    fireEvent.change(input, { target: { value: 'VPH' } })
    expect(screen.getByText(/O que significa VPH/)).toBeInTheDocument()
  })
})
