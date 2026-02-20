import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaContact } from '@/components/dashboard/ajuda/ajuda-contact'

describe('AjudaContact', () => {
  it('renders heading and description', () => {
    render(<AjudaContact />)
    expect(screen.getByRole('heading', { name: /Ainda precisa de ajuda/i })).toBeInTheDocument()
    expect(screen.getByText(/Nossa equipe está disponível para tirar suas dúvidas/)).toBeInTheDocument()
  })

  it('renders action buttons', () => {
    render(<AjudaContact />)
    expect(screen.getByRole('button', { name: /Chat de Suporte/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Documentação Completa/i })).toBeInTheDocument()
  })

  it('has data-slot ajuda-contact', () => {
    const { container } = render(<AjudaContact />)
    expect(container.querySelector('[data-slot="ajuda-contact"]')).toBeInTheDocument()
  })
})
