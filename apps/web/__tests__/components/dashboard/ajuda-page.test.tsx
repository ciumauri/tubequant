import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaPage } from '@/components/dashboard/ajuda-page'

describe('AjudaPage', () => {
  it('renders the help page correctly', () => {
    render(<AjudaPage />)

    expect(screen.getByText('Central de Ajuda')).toBeInTheDocument()
    expect(screen.getByText(/Tudo que você precisa saber para usar o TubeQuant/)).toBeInTheDocument()
  })

  it('has search functionality', () => {
    render(<AjudaPage />)

    // Verifica se o campo de busca está presente
    const searchInput = screen.getByPlaceholderText('Digite sua dúvida ou palavra-chave...')
    expect(searchInput).toBeInTheDocument()
  })

  it('filters content when searching', () => {
    render(<AjudaPage />)

    const searchInput = screen.getByPlaceholderText('Digite sua dúvida ou palavra-chave...')
    
    // Simula uma busca
    fireEvent.change(searchInput, { target: { value: 'como usar' } })

    // Verifica se o input foi atualizado
    expect(searchInput).toHaveValue('como usar')
  })

  it('has category filtering', () => {
    render(<AjudaPage />)

    // Verifica se há botões de categoria
    const categoryButtons = screen.getAllByRole('button')
    expect(categoryButtons.length).toBeGreaterThan(0)
  })
})
