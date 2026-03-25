import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { ThumbnailCard } from '@/components/dashboard/thumbnail-card'

jest.mock('@/lib/api/auth', () => ({
  getStoredToken: jest.fn(() => 'mock-token'),
}))

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: jest.fn(() => 'https://api.test'),
}))

const mockOnRegenerate = jest.fn()
const mockOnDownload = jest.fn()

describe('ThumbnailCard', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders empty state when no image', () => {
    render(
      <ThumbnailCard
        imageUrl={null}
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
      />
    )
    expect(screen.getByText(/Pré-visualização/i)).toBeInTheDocument()
    expect(screen.getByText(/O roteiro está pronto/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Gerar viral/i })).toBeInTheDocument()
  })

  it('renders skeleton when isLoading and no image', () => {
    render(
      <ThumbnailCard
        imageUrl={null}
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
        isLoading={true}
      />
    )
    expect(screen.getByText(/Pré-visualização/i)).toBeInTheDocument()
    expect(screen.queryByText(/O roteiro está pronto/i)).not.toBeInTheDocument()
  })

  it('renders generating state when isGenerating', () => {
    render(
      <ThumbnailCard
        imageUrl={null}
        isGenerating={true}
        onRegenerate={mockOnRegenerate}
      />
    )
    expect(screen.getByText(/IA Desenhando/i)).toBeInTheDocument()
    expect(screen.getByText(/Aplicando regras/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Regenerar viral|Gerar viral/i })).toBeDisabled()
  })

  it('renders image with data URL', () => {
    render(
      <ThumbnailCard
        imageUrl="data:image/png;base64,abc123"
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
      />
    )
    const img = screen.getByAltText('Thumbnail gerada')
    expect(img).toBeInTheDocument()
    expect(img).toHaveAttribute('src', 'data:image/png;base64,abc123')
    expect(screen.getByRole('button', { name: /Regenerar viral/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Baixar PNG/i })).toBeInTheDocument()
  })

  it('renders modelLabel default when not provided', () => {
    render(
      <ThumbnailCard
        imageUrl={null}
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
      />
    )
    expect(screen.getByText(/Gemini|Nano Banana/i)).toBeInTheDocument()
  })

  it('renders modelLabel in footer', () => {
    render(
      <ThumbnailCard
        imageUrl={null}
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
        modelLabel="Imagen 4"
      />
    )
    expect(screen.getByText('Imagen 4')).toBeInTheDocument()
   expect(screen.getByText(/Motor de geração/i)).toBeInTheDocument()
  })

  it('calls onRegenerate when GERAR VIRAL clicked', () => {
    render(
      <ThumbnailCard
        imageUrl={null}
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
      />
    )
    fireEvent.click(screen.getByRole('button', { name: /Gerar viral/i }))
    expect(mockOnRegenerate).toHaveBeenCalledTimes(1)
  })

  it('calls onRegenerate when REGENERAR VIRAL clicked', () => {
    render(
      <ThumbnailCard
        imageUrl="data:image/png;base64,x"
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
      />
    )
    fireEvent.click(screen.getByRole('button', { name: /Regenerar viral/i }))
    expect(mockOnRegenerate).toHaveBeenCalledTimes(1)
  })

  it('does not call onRegenerate when generating', () => {
    render(
      <ThumbnailCard
        imageUrl={null}
        isGenerating={true}
        onRegenerate={mockOnRegenerate}
      />
    )
    const btn = screen.getByRole('button', { name: /Regenerar viral|Gerar viral/i })
    fireEvent.click(btn)
    expect(mockOnRegenerate).not.toHaveBeenCalled()
  })

  it('calls onDownload when Baixar PNG clicked with data URL', () => {
    const appendChildSpy = jest.spyOn(document.body, 'appendChild')
    const removeChildSpy = jest.spyOn(document.body, 'removeChild')
    render(
      <ThumbnailCard
        imageUrl="data:image/png;base64,abc"
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
        onDownload={mockOnDownload}
      />
    )
    fireEvent.click(screen.getByRole('button', { name: /Baixar PNG/i }))
    expect(appendChildSpy).toHaveBeenCalled()
    expect(removeChildSpy).toHaveBeenCalled()
    expect(mockOnDownload).toHaveBeenCalled()
    appendChildSpy.mockRestore()
    removeChildSpy.mockRestore()
  })

  it('shows Baixar imagem when downloadUrl provided', () => {
    render(
      <ThumbnailCard
        imageUrl="data:image/png;base64,x"
        downloadUrl="/api/llm/generated-image/123"
        isGenerating={false}
        onRegenerate={mockOnRegenerate}
      />
    )
    expect(screen.getByRole('button', { name: /Baixar imagem/i })).toBeInTheDocument()
  })
})
