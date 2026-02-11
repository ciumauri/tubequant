import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaContact } from '@/components/dashboard/ajuda'

describe('AjudaContact', () => {
  it('renders contact section correctly', () => {
    render(<AjudaContact />)

    expect(screen.getByText('Ainda precisa de ajuda?')).toBeInTheDocument()
    expect(screen.getByText('Nossa equipe está disponível para tirar suas dúvidas e ajudar você a extrair o máximo do TubeQuant.')).toBeInTheDocument()
  })

  it('displays support chat button', () => {
    render(<AjudaContact />)

    const chatButton = screen.getByRole('button', { name: 'Chat de Suporte' })
    expect(chatButton).toBeInTheDocument()
    expect(chatButton).toHaveClass('bg-brand', 'text-brand-foreground', 'hover:bg-brand/90')
  })

  it('displays documentation button', () => {
    render(<AjudaContact />)

    const docsButton = screen.getByRole('button', { name: 'Documentação Completa' })
    expect(docsButton).toBeInTheDocument()
    expect(docsButton).toHaveClass('border-border', 'text-foreground', 'hover:bg-accent')
  })

  it('has support chat icon', () => {
    render(<AjudaContact />)

    const helpIcon = document.querySelector('[data-lucide="help-circle"]')
    expect(helpIcon).toBeInTheDocument()
  })

  it('has documentation icon', () => {
    render(<AjudaContact />)

    const bookIcon = document.querySelector('[data-lucide="book-open"]')
    expect(bookIcon).toBeInTheDocument()
  })

  it('renders within a card component', () => {
    render(<AjudaContact />)

    const card = screen.getByTestId('ajuda-contact')
    expect(card).toBeInTheDocument()
    expect(card).toHaveClass('border-border', 'bg-surface')
  })

  it('has centered content', () => {
    render(<AjudaContact />)

    const content = screen.getByText('Ainda precisa de ajuda?').closest('.text-center')
    expect(content).toHaveClass('text-center')
  })

  it('has proper spacing for buttons', () => {
    render(<AjudaContact />)

    const buttonContainer = screen.getByRole('button', { name: 'Chat de Suporte' }).parentElement
    expect(buttonContainer).toHaveClass('flex', 'justify-center', 'gap-4')
  })

  it('has correct typography for title', () => {
    render(<AjudaContact />)

    const title = screen.getByRole('heading', { level: 3 })
    expect(title).toHaveClass('mb-2', 'text-xl', 'font-bold', 'text-foreground')
  })

  it('has correct typography for description', () => {
    render(<AjudaContact />)

    const description = screen.getByText('Nossa equipe está disponível para tirar suas dúvidas e ajudar você a extrair o máximo do TubeQuant.')
    expect(description).toHaveClass('mb-6', 'text-muted-foreground')
  })

  it('has proper card content padding', () => {
    render(<AjudaContact />)

    const cardContent = screen.getByText('Ainda precisa de ajuda?').closest('.p-8')
    expect(cardContent).toHaveClass('p-8')
  })

  it('buttons have proper icon spacing', () => {
    render(<AjudaContact />)

    const chatButton = screen.getByRole('button', { name: 'Chat de Suporte' })
    const docsButton = screen.getByRole('button', { name: 'Documentação Completa' })

    expect(chatButton).toHaveClass('mr-2') // no ícone
    expect(docsButton).toHaveClass('mr-2') // no ícone
  })
})
