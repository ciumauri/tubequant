import React from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { LLMContentPanel } from '@/components/dashboard/llm/llm-content-panel'

const originalFetch = global.fetch

describe('LLMContentPanel', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    global.fetch = jest.fn()
  })

  afterEach(() => {
    global.fetch = originalFetch
  })

  it('shows loading state initially', () => {
    ;(global.fetch as jest.Mock).mockImplementation(() => new Promise(() => {}))
    render(<LLMContentPanel />)
    expect(screen.getByText('Carregando configurações...')).toBeInTheDocument()
  })

  it('shows empty state when no configs returned', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ configs: [] }),
    })
    render(<LLMContentPanel />)
    await waitFor(() => {
      expect(screen.getByText('Nenhuma configuração LLM')).toBeInTheDocument()
    })
    expect(screen.getByText(/Configure um provedor LLM para gerar conteúdo/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Configurar LLM/i })).toBeInTheDocument()
  })

  it('renders tabs and generators when configs are loaded', async () => {
    const mockConfigs = [
      {
        id: 'c1',
        provider: 'openai',
        display_name: 'OpenAI',
        model: 'gpt-4',
        available_models: ['gpt-4'],
      },
    ]
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ configs: mockConfigs }),
    })
    render(<LLMContentPanel />)
    await waitFor(() => {
      expect(screen.getByText('Gerador de Conteúdo AI')).toBeInTheDocument()
    })
    expect(screen.getByRole('tab', { name: 'Script' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Títulos' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Ideias' })).toBeInTheDocument()
  })

  it('shows empty state when fetch fails', async () => {
    ;(global.fetch as jest.Mock).mockRejectedValue(new Error('Network error'))
    render(<LLMContentPanel />)
    await waitFor(() => {
      expect(screen.getByText('Nenhuma configuração LLM')).toBeInTheDocument()
    })
  })
})
