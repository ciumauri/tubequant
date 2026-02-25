import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaFAQ } from '@/components/dashboard/ajuda/ajuda-faq'
import { faqData } from '@/components/dashboard/ajuda/data'

describe('AjudaFAQ', () => {
  const twoItems = faqData.slice(0, 2)

  it('renders section title', () => {
    render(
      <AjudaFAQ filteredFAQ={twoItems} expandedFAQ={null} setExpandedFAQ={jest.fn()} />
    )
    expect(screen.getByText('Perguntas Frequentes')).toBeInTheDocument()
  })

  it('renders filtered questions', () => {
    render(
      <AjudaFAQ filteredFAQ={twoItems} expandedFAQ={null} setExpandedFAQ={jest.fn()} />
    )
    expect(screen.getByText(/O que é o TubeQuant\?|What is TubeQuant\?/)).toBeInTheDocument()
    expect(screen.getByText(/Como encontro o ID|How do I find/)).toBeInTheDocument()
  })

  it('calls setExpandedFAQ when question is clicked', () => {
    const setExpandedFAQ = jest.fn()
    render(
      <AjudaFAQ filteredFAQ={twoItems} expandedFAQ={null} setExpandedFAQ={setExpandedFAQ} />
    )
    fireEvent.click(screen.getByText(/O que é o TubeQuant\?|What is TubeQuant\?/))
    expect(setExpandedFAQ).toHaveBeenCalledWith(0)
  })

  it('shows answer when expandedFAQ is 0', () => {
    render(
      <AjudaFAQ filteredFAQ={twoItems} expandedFAQ={0} setExpandedFAQ={jest.fn()} />
    )
    expect(screen.getByText(/ferramenta profissional|professional tool/)).toBeInTheDocument()
  })

  it('has data-slot ajuda-faq', () => {
    const { container } = render(
      <AjudaFAQ filteredFAQ={[]} expandedFAQ={null} setExpandedFAQ={jest.fn()} />
    )
    expect(container.querySelector('[data-slot="ajuda-faq"]')).toBeInTheDocument()
  })
})
