import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaHeader } from '@/components/dashboard/ajuda'

describe('AjudaHeader', () => {
  it('renders the help header correctly', () => {
    render(<AjudaHeader />)

    expect(screen.getByText('Central de Ajuda')).toBeInTheDocument()
    expect(screen.getByText(/Tudo que você precisa saber para usar o TubeQuant/)).toBeInTheDocument()
  })

  it('has correct styling classes', () => {
    render(<AjudaHeader />)

    const header = document.querySelector('[data-slot="ajuda-header"]')
    expect(header).toHaveClass('space-y-4', 'text-center')
  })

  it('displays title with correct typography', () => {
    render(<AjudaHeader />)

    const title = screen.getByRole('heading', { level: 1 })
    expect(title).toHaveClass('text-2xl', 'font-bold', 'text-foreground', 'sm:text-3xl')
  })

  it('displays description with correct styling', () => {
    render(<AjudaHeader />)

    const description = screen.getByText(/Tudo que você precisa saber/)
    expect(description).toHaveClass('text-sm', 'text-muted-foreground', 'sm:text-base')
  })
})
