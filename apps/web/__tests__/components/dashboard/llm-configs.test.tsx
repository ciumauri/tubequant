import React from 'react'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { LLMConfigs } from '@/components/dashboard/llm-configs'

const mockFetch = jest.fn()
beforeEach(() => {
  mockFetch.mockReset()
  global.fetch = mockFetch
})

jest.mock('@/lib/api/config', () => ({ API_BASE_URL: 'http://test' }))
jest.mock('@/lib/api/auth', () => ({ getStoredToken: () => 'token' }))

const providersPayload = [
  { name: 'openai', display_name: 'OpenAI', models: [{ name: 'gpt-4', free: false }], max_tokens: 4096, supports_streaming: false, supports_functions: false },
]

describe('LLMConfigs', () => {
  it('shows loading then content', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve([]) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalled()
    })
  })

  it('shows error when fetch fails', async () => {
    mockFetch.mockRejectedValueOnce(new Error('Network error'))
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve([]) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByText(/Failed to fetch data/i)).toBeInTheDocument()
    })
  })

  it('renders content after load', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(providersPayload),
      })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(3)
    })
    await waitFor(() => {
      expect(screen.getByText('LLM Configurations')).toBeInTheDocument()
    })
  })

  it('opens add form when Add Configuration is clicked', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('LLM Configurations')).toBeInTheDocument()
    })
    const addButtons = screen.getAllByRole('button', { name: /Add Configuration/i })
    fireEvent.click(addButtons[0])
    expect(screen.getByText('Add New LLM Configuration')).toBeInTheDocument()
    expect(screen.getByLabelText(/Provider/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/Enter your API key/i)).toBeInTheDocument()
  })

  it('renders config list when configs exist', async () => {
    const configs = [
      { id: 'c1', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'], created_at: '2024-01-01T00:00:00Z' },
    ]
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('OpenAI')).toBeInTheDocument()
    })
    expect(screen.getByText(/Model: gpt-4/)).toBeInTheDocument()
  })

  it('saves new config and refetches', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('LLM Configurations')).toBeInTheDocument()
    })
    const addButtons = screen.getAllByRole('button', { name: /Add Configuration/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => {
      expect(screen.getByText('Add New LLM Configuration')).toBeInTheDocument()
    })
    const providerSelect = document.querySelector('#provider')
    if (providerSelect) fireEvent.change(providerSelect, { target: { value: 'openai' } })
    await waitFor(() => {
      expect(document.querySelector('#model')).toBeInTheDocument()
    })
    const modelSelect = document.querySelector('#model')
    if (modelSelect) fireEvent.change(modelSelect, { target: { value: 'gpt-4' } })
    const keyInput = screen.getByPlaceholderText(/Enter your API key/i)
    fireEvent.change(keyInput, { target: { value: 'sk-test-key' } })
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ id: 'new-id' }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [{ id: 'new-id', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'], created_at: '2024-01-01T00:00:00Z' }] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    fireEvent.click(screen.getByRole('button', { name: /Save Configuration/i }))
    await waitFor(() => {
      expect(screen.getByText(/saved successfully/i)).toBeInTheDocument()
    })
  })

  it('test connection shows success message', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('LLM Configurations')).toBeInTheDocument()
    })
    const addButtons = screen.getAllByRole('button', { name: /Add Configuration/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Enter your API key/i)).toBeInTheDocument()
    })
    const providerSelect = document.querySelector('#provider')
    if (providerSelect) fireEvent.change(providerSelect, { target: { value: 'openai' } })
    const modelSelect = document.querySelector('#model')
    if (modelSelect) fireEvent.change(modelSelect, { target: { value: 'gpt-4' } })
    fireEvent.change(screen.getByPlaceholderText(/Enter your API key/i), { target: { value: 'sk-key' } })
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve({ success: true, response_time_ms: 120 }),
    })
    fireEvent.click(screen.getByRole('button', { name: /Test Connection/i }))
    await waitFor(() => {
      expect(screen.getByText(/Connection test successful/i)).toBeInTheDocument()
    })
  })

  it('cancel add form closes form', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('LLM Configurations')).toBeInTheDocument()
    })
    const addButtons = screen.getAllByRole('button', { name: /Add Configuration/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => {
      expect(screen.getByText('Add New LLM Configuration')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Cancel/i }))
    await waitFor(() => {
      expect(screen.queryByText('Add New LLM Configuration')).not.toBeInTheDocument()
    })
  })

  it('opens delete modal and confirm deletes config', async () => {
    const configs = [
      { id: 'c1', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'], created_at: '2024-01-01T00:00:00Z' },
    ]
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('OpenAI')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByTestId('delete-config-btn'))
    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })
    expect(screen.getByText('Excluir Configuração')).toBeInTheDocument()
    mockFetch
      .mockResolvedValueOnce({ ok: true })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    fireEvent.click(screen.getByRole('button', { name: /^Excluir$/i }))
    await waitFor(() => {
      expect(screen.getByText(/Configuration deleted successfully/i)).toBeInTheDocument()
    })
  })

  it('opens edit form when Edit is clicked on a config', async () => {
    const configs = [
      { id: 'c1', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'], created_at: '2024-01-01T00:00:00Z' },
    ]
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => expect(screen.getByText('OpenAI')).toBeInTheDocument())
    mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ api_key: 'sk-masked' }) })
    const cards = document.querySelectorAll('[data-slot="card"]')
    const configCard = Array.from(cards).find(c => c.textContent?.includes('OpenAI') && c.textContent?.includes('Model: gpt-4'))
    const editBtn = configCard?.querySelectorAll('button')[0]
    if (editBtn) fireEvent.click(editBtn)
    await waitFor(() => {
      expect(screen.getByText('Editar Configuração')).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: /Update Configuration/i })).toBeInTheDocument()
  })

  it('test connection shows error when success is false', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => expect(screen.getByText('LLM Configurations')).toBeInTheDocument())
    const addButtons = screen.getAllByRole('button', { name: /Add Configuration/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => expect(screen.getByPlaceholderText(/Enter your API key/i)).toBeInTheDocument())
    const providerSelect = document.querySelector('#provider')
    if (providerSelect) fireEvent.change(providerSelect, { target: { value: 'openai' } })
    const modelSelect = document.querySelector('#model')
    if (modelSelect) fireEvent.change(modelSelect, { target: { value: 'gpt-4' } })
    fireEvent.change(screen.getByPlaceholderText(/Enter your API key/i), { target: { value: 'sk-key' } })
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve({ success: false, error: 'Invalid API key' }),
    })
    fireEvent.click(screen.getByRole('button', { name: /Test Connection/i }))
    await waitFor(() => {
      expect(screen.getByText(/Connection test failed/i)).toBeInTheDocument()
    })
  })

  it('shows error when save config fails', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => expect(screen.getByText('LLM Configurations')).toBeInTheDocument())
    const addButtons = screen.getAllByRole('button', { name: /Add Configuration/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => expect(screen.getByPlaceholderText(/Enter your API key/i)).toBeInTheDocument())
    const providerSelect = document.querySelector('#provider')
    if (providerSelect) fireEvent.change(providerSelect, { target: { value: 'openai' } })
    const modelSelect = document.querySelector('#model')
    if (modelSelect) fireEvent.change(modelSelect, { target: { value: 'gpt-4' } })
    fireEvent.change(screen.getByPlaceholderText(/Enter your API key/i), { target: { value: 'sk-key' } })
    mockFetch.mockResolvedValueOnce({
      ok: false,
      json: () => Promise.resolve({ detail: 'Invalid API key format' }),
    })
    fireEvent.click(screen.getByRole('button', { name: /Save Configuration/i }))
    await waitFor(() => {
      expect(screen.getByText(/Invalid API key format|Failed to save/i)).toBeInTheDocument()
    })
  })
})
