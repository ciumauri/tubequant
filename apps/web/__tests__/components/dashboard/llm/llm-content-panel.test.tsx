import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import { LLMContentPanel } from '@/components/dashboard/llm/llm-content-panel'

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
}))

jest.mock('@/lib/contexts/locale-context', () => ({ useLocale: jest.fn() }))

jest.mock('@/components/dashboard/llm/script-generator', () => ({
  ScriptGenerator: ({ onScriptGenerated }: { onScriptGenerated?: (c: unknown) => void }) => (
    <div>
      <span>ScriptGenerator</span>
      <button type="button" onClick={() => onScriptGenerated?.({ script: 'mock', metadata: {} })}>
        Mock generate script
      </button>
    </div>
  ),
}))

jest.mock('@/components/dashboard/llm/title-generator', () => ({
  TitleGenerator: ({ onTitlesGenerated }: { onTitlesGenerated?: (c: unknown) => void }) => (
    <div>
      <span>TitleGenerator</span>
      <button type="button" onClick={() => onTitlesGenerated?.({ titles: [], metadata: {} })}>
        Mock generate titles
      </button>
    </div>
  ),
}))

jest.mock('@/components/dashboard/llm/idea-generator', () => ({
  IdeaGenerator: ({ onIdeasGenerated }: { onIdeasGenerated?: (c: unknown) => void }) => (
    <div>
      <span>IdeaGenerator</span>
      <button type="button" onClick={() => onIdeasGenerated?.({ ideas: [], metadata: {} })}>
        Mock generate ideas
      </button>
    </div>
  ),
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

  it('calls onContentGenerated(script) when script generator fires callback', async () => {
    const mockConfigs = [
      { id: 'c1', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'] },
    ]
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ configs: mockConfigs }),
    })
    const onContentGenerated = jest.fn()
    render(<LLMContentPanel onContentGenerated={onContentGenerated} />)
    await waitFor(() => expect(screen.getByRole('tab', { name: 'Script' })).toBeInTheDocument())
    fireEvent.click(screen.getByRole('tab', { name: 'Script' }))
    await waitFor(() => expect(screen.getByText('Mock generate script')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: 'Mock generate script' }))
    expect(onContentGenerated).toHaveBeenCalledWith('script', expect.objectContaining({ script: 'mock' }))
    expect(screen.getByText('Conteúdo gerado com sucesso!')).toBeInTheDocument()
  })

  it('calls onContentGenerated(titles) when title generator fires callback', async () => {
    const user = userEvent.setup()
    const mockConfigs = [
      { id: 'c1', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'] },
    ]
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ configs: mockConfigs }),
    })
    const onContentGenerated = jest.fn()
    render(<LLMContentPanel onContentGenerated={onContentGenerated} />)
    await waitFor(() => expect(screen.getByRole('tab', { name: 'Títulos' })).toBeInTheDocument())
    await user.click(screen.getByRole('tab', { name: 'Títulos' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Mock generate titles' })).toBeInTheDocument())
    await user.click(screen.getByRole('button', { name: 'Mock generate titles' }))
    expect(onContentGenerated).toHaveBeenCalledWith('titles', expect.objectContaining({ titles: [] }))
  })

  it('calls onContentGenerated(ideas) when idea generator fires callback', async () => {
    const user = userEvent.setup()
    const mockConfigs = [
      { id: 'c1', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'] },
    ]
    ;(global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ configs: mockConfigs }),
    })
    const onContentGenerated = jest.fn()
    render(<LLMContentPanel onContentGenerated={onContentGenerated} />)
    await waitFor(() => expect(screen.getByRole('tab', { name: 'Ideias' })).toBeInTheDocument())
    await user.click(screen.getByRole('tab', { name: 'Ideias' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Mock generate ideas' })).toBeInTheDocument())
    await user.click(screen.getByRole('button', { name: 'Mock generate ideas' }))
    expect(onContentGenerated).toHaveBeenCalledWith('ideas', expect.objectContaining({ ideas: [] }))
  })
})
