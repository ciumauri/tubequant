import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { NicheExplorer } from '@/components/dashboard/niche-explorer'

jest.mock('next/navigation', () => ({
  useSearchParams: () => new URLSearchParams(),
}))

describe('NicheExplorer', () => {
  it('renders explorer title and search', () => {
    render(<NicheExplorer />)
    expect(screen.getByText('Explorador de Vídeos')).toBeInTheDocument()
    expect(screen.getByLabelText(/Buscar por keyword/i)).toBeInTheDocument()
  })
})
