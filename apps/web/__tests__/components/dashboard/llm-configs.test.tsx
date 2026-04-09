import React from 'react'
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import { LLMConfigs } from '@/components/dashboard/llm-configs'

const mockFetch = jest.fn()
beforeEach(() => {
  mockFetch.mockReset()
  global.fetch = mockFetch
})

jest.mock('@/lib/api/config', () => ({ getApiBaseUrl: () => 'http://test' }))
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
      expect(screen.getByText(/Erro ao carregar configurações/i)).toBeInTheDocument()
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
      expect(screen.getByText('Provedores LLM')).toBeInTheDocument()
    })
  })

  it('opens add form when Adicionar configuração is clicked', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('Provedores LLM')).toBeInTheDocument()
    })
    const addButtons = screen.getAllByRole('button', { name: /Adicionar configuração/i })
    fireEvent.click(addButtons[0])
    expect(screen.getByText('Nova configuração LLM')).toBeInTheDocument()
    expect(screen.getByLabelText(/Nome desta chave/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Provedor/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/Sua chave API/i)).toBeInTheDocument()
  })

  it('renders config list when configs exist', async () => {
    const configs = [
      { id: 'c1', provider: 'openai', display_name: 'OpenAI', config_name: 'Chave principal', model: 'gpt-4', available_models: ['gpt-4'], created_at: '2024-01-01T00:00:00Z' },
    ]
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('Chave principal')).toBeInTheDocument()
    })
    expect(screen.getByText(/Modelo:/)).toBeInTheDocument()
    const modelCell = screen.getByText((_, el) => el?.tagName === 'P' && (el?.textContent || '').includes('OpenAI') && (el?.textContent || '').includes('Modelo: gpt-4'))
    expect(modelCell).toBeInTheDocument()
  })

  it('saves new config and refetches', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('Provedores LLM')).toBeInTheDocument()
    })
    const addButtons = screen.getAllByRole('button', { name: /Adicionar configuração/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => {
      expect(screen.getByText('Nova configuração LLM')).toBeInTheDocument()
    })
    const providerSelect = document.querySelector('#provider')
    if (providerSelect) fireEvent.change(providerSelect, { target: { value: 'openai' } })
    await waitFor(() => {
      expect(document.querySelector('#model')).toBeInTheDocument()
    })
    const modelSelect = document.querySelector('#model')
    if (modelSelect) fireEvent.change(modelSelect, { target: { value: 'gpt-4' } })
    const keyInput = screen.getByPlaceholderText(/Sua chave API/i)
    fireEvent.change(keyInput, { target: { value: 'sk-test-key' } })
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ id: 'new-id' }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [{ id: 'new-id', provider: 'openai', display_name: 'OpenAI', model: 'gpt-4', available_models: ['gpt-4'], created_at: '2024-01-01T00:00:00Z' }] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    fireEvent.click(screen.getByRole('button', { name: /Salvar configuração/i }))
    await waitFor(() => {
      expect(screen.getByText(/salva com sucesso/i)).toBeInTheDocument()
    })
  })

  it('test connection shows success message', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('Provedores LLM')).toBeInTheDocument()
    })
    const addButtons = screen.getAllByRole('button', { name: /Adicionar configuração/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Sua chave API/i)).toBeInTheDocument()
    })
    const providerSelect = document.querySelector('#provider')
    if (providerSelect) fireEvent.change(providerSelect, { target: { value: 'openai' } })
    const modelSelect = document.querySelector('#model')
    if (modelSelect) fireEvent.change(modelSelect, { target: { value: 'gpt-4' } })
    fireEvent.change(screen.getByPlaceholderText(/Sua chave API/i), { target: { value: 'sk-key' } })
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve({ success: true, response_time_ms: 120 }),
    })
    fireEvent.click(screen.getByRole('button', { name: /Testar conexão/i }))
    await waitFor(() => {
      expect(screen.getByText(/Conexão OK!/i)).toBeInTheDocument()
    })
  })

  it('cancel add form closes form', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText('Provedores LLM')).toBeInTheDocument()
    })
    const addButtons = screen.getAllByRole('button', { name: /Adicionar configuração/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => {
      expect(screen.getByText('Nova configuração LLM')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Cancelar/i }))
    await waitFor(() => {
      expect(screen.queryByText('Nova configuração LLM')).not.toBeInTheDocument()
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
    const dialog = screen.getByRole('dialog')
    fireEvent.click(within(dialog).getByRole('button', { name: /^Excluir$/i }))
    await waitFor(() => {
      expect(screen.getByText(/excluída com sucesso/i)).toBeInTheDocument()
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
    const editBtn = screen.getByTitle('Editar')
    fireEvent.click(editBtn)
    await waitFor(() => {
      expect(screen.getByText('Editar configuração')).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: /Atualizar configuração/i })).toBeInTheDocument()
  })

  it('updates config successfully when Atualizar configuração is clicked after key loads', async () => {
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
    fireEvent.click(screen.getByTitle('Editar'))
    await waitFor(() => expect(screen.getByText('Editar configuração')).toBeInTheDocument())
    await waitFor(
      () => expect(screen.getByRole('button', { name: /Atualizar configuração/i })).not.toBeDisabled(),
      { timeout: 3000 }
    )
    mockFetch
      .mockResolvedValueOnce({ ok: true })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    fireEvent.click(screen.getByRole('button', { name: /Atualizar configuração/i }))
    await waitFor(() => {
      expect(screen.getByText(/atualizada com sucesso|Configuração atualizada/i)).toBeInTheDocument()
    })
  })

  it('shows error when update config POST fails', async () => {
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
    fireEvent.click(screen.getByTitle('Editar'))
    await waitFor(() => expect(screen.getByText('Editar configuração')).toBeInTheDocument())
    await waitFor(
      () => expect(screen.getByRole('button', { name: /Atualizar configuração/i })).not.toBeDisabled(),
      { timeout: 3000 }
    )
    mockFetch.mockResolvedValueOnce({ ok: false, json: () => Promise.resolve({ detail: 'Invalid' }) })
    fireEvent.click(screen.getByRole('button', { name: /Atualizar configuração/i }))
    await waitFor(() => {
      expect(screen.getByText(/Falha ao atualizar configuração/i)).toBeInTheDocument()
    })
  })

  it('test connection shows error when success is false', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => expect(screen.getByText('Provedores LLM')).toBeInTheDocument())
    const addButtons = screen.getAllByRole('button', { name: /Adicionar configuração/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => expect(screen.getByPlaceholderText(/Sua chave API/i)).toBeInTheDocument())
    const providerSelect = document.querySelector('#provider')
    if (providerSelect) fireEvent.change(providerSelect, { target: { value: 'openai' } })
    const modelSelect = document.querySelector('#model')
    if (modelSelect) fireEvent.change(modelSelect, { target: { value: 'gpt-4' } })
    fireEvent.change(screen.getByPlaceholderText(/Sua chave API/i), { target: { value: 'sk-key' } })
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve({ success: false, error: 'Invalid API key' }),
    })
    fireEvent.click(screen.getByRole('button', { name: /Testar conexão/i }))
    await waitFor(() => {
      expect(screen.getByText(/Falha no teste/i)).toBeInTheDocument()
    })
  })

  it('mostra estatísticas de uso e breakdown por provedor', async () => {
    const stats = {
      period_days: 30,
      total_requests: 10,
      success_rate: 95.5,
      successful_requests: 9,
      total_tokens: 1000,
      total_cost_usd: '0.05',
      avg_response_time_ms: 200,
      provider_breakdown: {
        openai: { requests: 10, tokens: 1000, cost: 0.05 },
      },
    }
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats }) })
    render(<LLMConfigs />)
    await waitFor(() => {
      expect(screen.getByText(/Uso por provedor/i)).toBeInTheDocument()
    })
    expect(screen.getByText('openai')).toBeInTheDocument()
    expect(screen.getByText(/10.*requisições/i)).toBeInTheDocument()
  })

  it('shows error when save config fails', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(providersPayload) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ configs: [] }) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ stats: null }) })
    render(<LLMConfigs />)
    await waitFor(() => expect(screen.getByText('Provedores LLM')).toBeInTheDocument())
    const addButtons = screen.getAllByRole('button', { name: /Adicionar configuração/i })
    fireEvent.click(addButtons[0])
    await waitFor(() => expect(screen.getByPlaceholderText(/Sua chave API/i)).toBeInTheDocument())
    const providerSelect = document.querySelector('#provider')
    if (providerSelect) fireEvent.change(providerSelect, { target: { value: 'openai' } })
    const modelSelect = document.querySelector('#model')
    if (modelSelect) fireEvent.change(modelSelect, { target: { value: 'gpt-4' } })
    fireEvent.change(screen.getByPlaceholderText(/Sua chave API/i), { target: { value: 'sk-key' } })
    mockFetch.mockResolvedValueOnce({
      ok: false,
      json: () => Promise.resolve({ detail: 'Invalid API key format' }),
    })
    fireEvent.click(screen.getByRole('button', { name: /Salvar configuração/i }))
    await waitFor(() => {
      expect(screen.getByText(/Invalid API key format|Falha ao salvar/i)).toBeInTheDocument()
    })
  })
})
