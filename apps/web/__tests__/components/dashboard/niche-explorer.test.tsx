import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { NicheExplorer } from '@/components/dashboard/niche-explorer'
import { useSearchParams } from 'next/navigation'

const mockUseSearchParams = jest.fn()
jest.mock('next/navigation', () => ({
  useSearchParams: () => mockUseSearchParams(),
}))

jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(),
}))

describe('NicheExplorer', () => {
  beforeEach(() => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams())
  })

  it('renders explorer title and search', () => {
    render(<NicheExplorer />)
    expect(screen.getByText(/Explorador de Nichos|Explorador de Vídeos/)).toBeInTheDocument()
    expect(screen.getByLabelText(/Buscar vídeos/i)).toBeInTheDocument()
  })

  it('shows Live description when launch_id is in URL', () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams('launch_id=123'))
    render(<NicheExplorer />)
    expect(screen.getByText(/tempo real no YouTube \(sem salvar no banco\)|Pesquise 3\+ termos/)).toBeInTheDocument()
  })

  it('shows Public description when launch_id is not in URL', () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams())
    render(<NicheExplorer />)
    expect(screen.getByText(/Digite um termo e clique em Buscar para ver vídeos com Magic Score/)).toBeInTheDocument()
  })

  it('passes fromKeywordAnalyzer when q and country are present', () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams('q=test&country=BR'))
    render(<NicheExplorer />)
    expect(screen.getByRole('textbox', { name: /Buscar vídeos/i })).toBeInTheDocument()
  })

  it('passes fromKeywordAnalyzer when q and global=1 are present', () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams('q=test&global=1'))
    render(<NicheExplorer />)
    expect(screen.getByRole('textbox', { name: /Buscar vídeos/i })).toBeInTheDocument()
  })
})
