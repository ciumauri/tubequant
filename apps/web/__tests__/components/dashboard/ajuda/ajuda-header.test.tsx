import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaHeader } from '@/components/dashboard/ajuda/ajuda-header'

describe('AjudaHeader', () => {
  it('renders title and description', () => {
    render(<AjudaHeader />)
    expect(screen.getByRole('heading', { name: 'Central de Ajuda' })).toBeInTheDocument()
    expect(
      screen.getByText(/Tudo que você precisa saber para usar o TubeQuant/)
    ).toBeInTheDocument()
  })

  it('has ajuda-header data slot', () => {
    const { container } = render(<AjudaHeader />)
    expect(container.querySelector('[data-slot="ajuda-header"]')).toBeInTheDocument()
  })
})
