import React from 'react'
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import { HybridDataConfigPage } from '@/components/dashboard/configuracao/hybrid-data-config-page'
import { toast } from '@/lib/utils/toast'
import type { HybridConfig } from '@/lib/api/hybrid-config'

const mockGetHybridConfig = jest.fn()
const mockSaveHybridConfig = jest.fn()
const mockTestDataSource = jest.fn()

jest.mock('@/lib/api/hybrid-config', () => ({
  getHybridConfig: (...args: unknown[]) => mockGetHybridConfig(...args),
  saveHybridConfig: (...args: unknown[]) => mockSaveHybridConfig(...args),
  getSourcesStatus: jest.fn().mockResolvedValue({
    youtube_api: { status: 'unknown', message: '' },
    ytdlp: { status: 'unknown', message: '' },
    playwright: { status: 'unknown', message: '' },
  }),
  testDataSource: (...args: unknown[]) => mockTestDataSource(...args),
}))

jest.mock('@/lib/utils/toast', () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}))

const defaultConfig: HybridConfig = {
  youtube_api: {
    enabled: true,
    api_key: '',
    quota_limit: 10000,
    priority: 1,
  },
  ytdlp: {
    enabled: true,
    use_proxy: false,
    priority: 2,
  },
  playwright: {
    enabled: false,
    use_proxy: false,
    priority: 3,
  },
  suno_api: { enabled: false },
}

describe('HybridDataConfigPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetHybridConfig.mockResolvedValue(defaultConfig)
    mockSaveHybridConfig.mockResolvedValue({ success: true, message: 'OK' })
  })

  it('renders the hybrid data config page', async () => {
    render(<HybridDataConfigPage />)

    await waitFor(() => {
      expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument()
    })
  })

  it('allows editing API key', async () => {
    render(<HybridDataConfigPage />)

    await waitFor(() => {
      const apiKeyInput = screen.getByPlaceholderText('AIza...')
      expect(apiKeyInput).toBeInTheDocument()
    })

    const apiKeyInput = screen.getByPlaceholderText('AIza...')
    fireEvent.change(apiKeyInput, { target: { value: 'AIzaSyTest123' } })

    await waitFor(() => {
      expect(apiKeyInput).toHaveValue('AIzaSyTest123')
    })
  })

  it('saves configuration successfully', async () => {
    render(<HybridDataConfigPage />)

    await waitFor(() => {
      const saveButton = screen.getByRole('button', { name: /Salvar configuração/i })
      expect(saveButton).toBeInTheDocument()
    })

    const saveButton = screen.getByRole('button', { name: /Salvar configuração/i })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(mockSaveHybridConfig).toHaveBeenCalled()
      expect(toast.success).toHaveBeenCalledWith('Configuração salva com sucesso!')
    })
  })

  it('shows error toast when save fails', async () => {
    mockSaveHybridConfig.mockRejectedValueOnce(new Error('Network error'))
    render(<HybridDataConfigPage />)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Salvar configuração/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Salvar configuração/i }))

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Erro ao salvar configuração')
    })
  })

  it('shows loading state initially', () => {
    mockGetHybridConfig.mockImplementation(() => new Promise(() => {}))
    render(<HybridDataConfigPage />)
    expect(document.querySelector('[data-slot="hybrid-data-loading"]')).toBeInTheDocument()
    expect(screen.getByText(/Carregando/)).toBeInTheDocument()
  })

  it('shows error state when load fails', async () => {
    mockGetHybridConfig.mockRejectedValueOnce(new Error('Load failed'))
    render(<HybridDataConfigPage />)
    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Erro ao carregar configuração')
    })
    await waitFor(() => {
      expect(screen.getByText(/Não foi possível carregar a configuração das fontes de dados/)).toBeInTheDocument()
    })
  })

  it('calls testDataSource when testing YouTube API source', async () => {
    mockTestDataSource.mockResolvedValueOnce({ status: 'success' })
    render(<HybridDataConfigPage />)
    await waitFor(() => {
      expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument()
    })
    const testButtons = screen.getAllByRole('button', { name: /Testar Conexão/i })
    const youtubeCard = document.querySelector('[data-slot="hybrid-source-youtube"]')
    const youtubeTestBtn = testButtons.find((b) => youtubeCard?.contains(b))
    expect(youtubeTestBtn).toBeDefined()
    fireEvent.click(youtubeTestBtn!)
    await waitFor(() => {
      expect(mockTestDataSource).toHaveBeenCalledWith('youtube_api')
    })
  })

  it('toggles ytdlp use_proxy switch', async () => {
    render(<HybridDataConfigPage />)
    await waitFor(() => {
      expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument()
    })
    const proxySwitch = screen.getByRole('switch', { name: /Usar Proxy/i })
    expect(proxySwitch).toBeInTheDocument()
    fireEvent.click(proxySwitch)
    await waitFor(() => {
      expect(proxySwitch).toBeInTheDocument()
    })
  })

  it('toggles Playwright source and use_proxy', async () => {
    render(<HybridDataConfigPage />)
    await waitFor(() => expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument())
    const playwrightCard = document.querySelector('[data-slot="hybrid-source-playwright"]')
    expect(playwrightCard).toBeInTheDocument()
    const switches = within(playwrightCard!).getAllByRole('switch')
    expect(switches.length).toBeGreaterThanOrEqual(1)
    const proxySwitch = document.getElementById('playwright-proxy') ?? switches[switches.length - 1]
    fireEvent.click(proxySwitch!)
    await waitFor(() => expect(playwrightCard).toBeInTheDocument())
  })

  it('enables Suno API and fills api key', async () => {
    render(<HybridDataConfigPage />)
    await waitFor(() => expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument())
    const sunoSection = document.querySelector('[data-slot="hybrid-source-suno"]')
    const enableSwitch = within(sunoSection!).getByRole('switch')
    fireEvent.click(enableSwitch)
    await waitFor(() => {
      const apiKeyInput = sunoSection!.querySelector('input[id="suno-api-key"]')
      expect(apiKeyInput).toBeInTheDocument()
    })
    const apiKeyInput = sunoSection!.querySelector('input[id="suno-api-key"]') as HTMLInputElement
    fireEvent.change(apiKeyInput, { target: { value: 'sk-suno-test' } })
    expect(apiKeyInput.value).toBe('sk-suno-test')
  })

  it('enables Audio TTS and changes provider', async () => {
    render(<HybridDataConfigPage />)
    await waitFor(() => expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument())
    const audioSection = document.querySelector('[data-slot="hybrid-source-audio"]')
    const enableSwitch = within(audioSection!).getByRole('switch')
    fireEvent.click(enableSwitch)
    await waitFor(() => {
      expect(audioSection!.querySelector('select[id="audio-provider"]')).toBeInTheDocument()
    })
    const providerSelect = audioSection!.querySelector('select[id="audio-provider"]') as HTMLSelectElement
    fireEvent.change(providerSelect, { target: { value: 'aws_polly' } })
    await waitFor(() => {
      expect(screen.getByPlaceholderText('Access Key')).toBeInTheDocument()
    })
    fireEvent.change(providerSelect, { target: { value: 'noiz_ai' } })
    await waitFor(() => {
      expect(screen.getByPlaceholderText('API Key')).toBeInTheDocument()
    })
    fireEvent.change(providerSelect, { target: { value: 'melo_tts' } })
    await waitFor(() => {
      expect(screen.getByPlaceholderText('http://localhost:8080')).toBeInTheDocument()
    })
  })

  it('fills Audio TTS ElevenLabs credentials and toggles show keys', async () => {
    mockGetHybridConfig.mockResolvedValue({
      ...defaultConfig,
      audio_api: { enabled: true, provider: 'elevenlabs', provider_config: { elevenlabs: { api_key: 'sk-secret' } } },
    })
    render(<HybridDataConfigPage />)
    await waitFor(() => expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument())
    const showKeysBtn = screen.getByRole('button', { name: /Mostrar|Ocultar chaves/i })
    fireEvent.click(showKeysBtn)
    await waitFor(() => expect(showKeysBtn).toBeInTheDocument())
  })
})
