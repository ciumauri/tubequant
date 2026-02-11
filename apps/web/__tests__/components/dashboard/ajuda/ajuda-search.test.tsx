import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaSearch } from '@/components/dashboard/ajuda'

describe('AjudaSearch', () => {
  const mockSetSearchTerm = jest.fn()
  const mockSetSelectedCategory = jest.fn()

  beforeEach(() => {
    mockSetSearchTerm.mockClear()
    mockSetSelectedCategory.mockClear()
  })

  it('renders search section correctly', () => {
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={mockSetSearchTerm}
        selectedCategory="todos"
        setSelectedCategory={mockSetSelectedCategory}
      />
    )

    expect(screen.getByText('Busca Rápida')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Digite sua dúvida ou palavra-chave...')).toBeInTheDocument()
  })

  it('displays search input with correct value', () => {
    render(
      <AjudaSearch
        searchTerm="teste de busca"
        setSearchTerm={mockSetSearchTerm}
        selectedCategory="todos"
        setSelectedCategory={mockSetSelectedCategory}
      />
    )

    const searchInput = screen.getByPlaceholderText('Digite sua dúvida ou palavra-chave...')
    expect(searchInput).toHaveValue('teste de busca')
  })

  it('calls setSearchTerm when typing in search input', () => {
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={mockSetSearchTerm}
        selectedCategory="todos"
        setSelectedCategory={mockSetSelectedCategory}
      />
    )

    const searchInput = screen.getByPlaceholderText('Digite sua dúvida ou palavra-chave...')
    fireEvent.change(searchInput, { target: { value: 'nova busca' } })

    expect(mockSetSearchTerm).toHaveBeenCalledWith('nova busca')
  })

  it('displays category buttons', () => {
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={mockSetSearchTerm}
        selectedCategory="todos"
        setSelectedCategory={mockSetSelectedCategory}
      />
    )

    // Verifica se há botões de categoria
    const categoryButtons = screen.getAllByRole('button')
    expect(categoryButtons.length).toBeGreaterThan(0)
    
    // Verifica se a categoria "Todos" está presente
    expect(screen.getByText('Todos')).toBeInTheDocument()
  })

  it('highlights selected category', () => {
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={mockSetSearchTerm}
        selectedCategory="básico"
        setSelectedCategory={mockSetSelectedCategory}
      />
    )

    const basicButton = screen.getByText('Básico')
    expect(basicButton).toHaveClass('bg-blue-100', 'text-blue-800')
  })

  it('calls setSelectedCategory when category button is clicked', () => {
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={mockSetSearchTerm}
        selectedCategory="todos"
        setSelectedCategory={mockSetSelectedCategory}
      />
    )

    const basicButton = screen.getByText('Básico')
    fireEvent.click(basicButton)

    expect(mockSetSelectedCategory).toHaveBeenCalledWith('básico')
  })

  it('has search icon', () => {
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={mockSetSearchTerm}
        selectedCategory="todos"
        setSelectedCategory={mockSetSelectedCategory}
      />
    )

    // Verifica se o ícone de busca está presente
    const searchIcon = document.querySelector('[data-lucide="search"]')
    expect(searchIcon).toBeInTheDocument()
  })

  it('renders within a card component', () => {
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={mockSetSearchTerm}
        selectedCategory="todos"
        setSelectedCategory={mockSetSelectedCategory}
      />
    )

    const card = screen.getByTestId('ajuda-search')
    expect(card).toBeInTheDocument()
    expect(card).toHaveClass('border-border')
  })
})
