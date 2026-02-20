import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaSearch } from '@/components/dashboard/ajuda/ajuda-search'

describe('AjudaSearch', () => {
  it('renders search input and title', () => {
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={jest.fn()}
        selectedCategory="todos"
        setSelectedCategory={jest.fn()}
      />
    )
    expect(screen.getByText('Busca Rápida')).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/Digite sua dúvida/)).toBeInTheDocument()
  })

  it('calls setSearchTerm on input change', () => {
    const setSearchTerm = jest.fn()
    render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={setSearchTerm}
        selectedCategory="todos"
        setSelectedCategory={jest.fn()}
      />
    )
    fireEvent.change(screen.getByPlaceholderText(/Digite sua dúvida/), { target: { value: 'test' } })
    expect(setSearchTerm).toHaveBeenCalledWith('test')
  })

  it('has data-slot ajuda-search', () => {
    const { container } = render(
      <AjudaSearch
        searchTerm=""
        setSearchTerm={jest.fn()}
        selectedCategory="todos"
        setSelectedCategory={jest.fn()}
      />
    )
    expect(container.querySelector('[data-slot="ajuda-search"]')).toBeInTheDocument()
  })
})
