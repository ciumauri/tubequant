import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaFAQ } from '@/components/dashboard/ajuda'
import { faqData } from '@/components/dashboard/ajuda'

describe('AjudaFAQ', () => {
  const mockSetExpandedFAQ = jest.fn()

  beforeEach(() => {
    mockSetExpandedFAQ.mockClear()
  })

  it('renders FAQ section correctly', () => {
    render(
      <AjudaFAQ
        filteredFAQ={faqData}
        expandedFAQ={null}
        setExpandedFAQ={mockSetExpandedFAQ}
      />
    )

    expect(screen.getByText('Perguntas Frequentes')).toBeInTheDocument()
  })

  it('displays FAQ items', () => {
    render(
      <AjudaFAQ
        filteredFAQ={faqData}
        expandedFAQ={null}
        setExpandedFAQ={mockSetExpandedFAQ}
      />
    )

    // Verifica se há perguntas renderizadas
    expect(screen.getByText(faqData[0].question)).toBeInTheDocument()
  })

  it('expands FAQ item when clicked', () => {
    render(
      <AjudaFAQ
        filteredFAQ={faqData}
        expandedFAQ={null}
        setExpandedFAQ={mockSetExpandedFAQ}
      />
    )

    const firstQuestion = screen.getByText(faqData[0].question)
    fireEvent.click(firstQuestion)

    expect(mockSetExpandedFAQ).toHaveBeenCalledWith(0)
  })

  it('displays answer when FAQ item is expanded', () => {
    render(
      <AjudaFAQ
        filteredFAQ={faqData}
        expandedFAQ={0}
        setExpandedFAQ={mockSetExpandedFAQ}
      />
    )

    expect(screen.getByText(faqData[0].answer)).toBeInTheDocument()
  })

  it('hides answer when FAQ item is collapsed', () => {
    render(
      <AjudaFAQ
        filteredFAQ={faqData}
        expandedFAQ={null}
        setExpandedFAQ={mockSetExpandedFAQ}
      />
    )

    expect(screen.queryByText(faqData[0].answer)).not.toBeInTheDocument()
  })

  it('renders empty state when no FAQ items', () => {
    render(
      <AjudaFAQ
        filteredFAQ={[]}
        expandedFAQ={null}
        setExpandedFAQ={mockSetExpandedFAQ}
      />
    )

    expect(screen.getByText('Perguntas Frequentes')).toBeInTheDocument()
    expect(screen.queryByText(faqData[0].question)).not.toBeInTheDocument()
  })
})
