import React from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { LLMContentPanel } from '@/components/dashboard/llm/llm-content-panel'

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
}))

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
    expect(screen.getByText(/Configure um provedor de IA em Configurações para usar o gerador/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Ir para Configurações/i })).toBeInTheDocument()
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
      expect(screen.getByRole('tab', { name: 'Script' })).toBeInTheDocument()
    })
    expect(screen.getByRole('tab', { name: 'Títulos' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Ideias' })).toBeInTheDocument()
  })

  it('shows empty state when fetch fails', async () => {
    const errLog = jest.spyOn(console, 'error').mockImplementation(() => {})
    ;(global.fetch as jest.Mock).mockRejectedValue(new Error('Network error'))
    render(<LLMContentPanel />)
    await waitFor(() => {
      expect(screen.getByText('Nenhuma configuração LLM')).toBeInTheDocument()
    })
    errLog.mockRestore()
  })

  it('shows compact loading state when compact=true', () => {
    ;(global.fetch as jest.Mock).mockImplementation(() => new Promise(() => {}))
    render(<LLMContentPanel compact />)
    expect(screen.getByText('Carregando configurações...')).toBeInTheDocument()
  })

  it('shows compact empty state when no configs and compact=true', async () => {
    ;(global.fetch as jest.Mock).mockResolvedValue({ ok: true, json: () => Promise.resolve({ configs: [] }) })
    render(<LLMContentPanel compact />)
    await waitFor(() => {
      expect(screen.getByText('Nenhuma configuração LLM')).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: /Configurar LLM|Ir para Configurações/i })).toBeInTheDocument()
  })

  it('shows compact panel with tabs when configs loaded and compact=true', async () => {
    const mockConfigs = [
      { id: 'c1', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'] },
    ]
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ configs: mockConfigs }),
    })
    render(<LLMContentPanel compact />)
    await waitFor(() => {
      expect(screen.getByText('Gerador de Conteúdo AI')).toBeInTheDocument()
    })
    expect(screen.getByRole('tab', { name: 'Script' })).toBeInTheDocument()
  })
})
