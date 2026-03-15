/**
 * Tests for AudioConfigs component
 */
import React from 'react'
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AudioConfigs } from '@/components/dashboard/audio-configs'
import * as audioApi from '@/lib/api/audio'

jest.mock('@/lib/api/audio')

const mockListAudioProviders = audioApi.listAudioProviders as jest.MockedFunction<typeof audioApi.listAudioProviders>
const mockListAudioConfigs = audioApi.listAudioConfigs as jest.MockedFunction<typeof audioApi.listAudioConfigs>
const mockCreateAudioConfig = audioApi.createAudioConfig as jest.MockedFunction<typeof audioApi.createAudioConfig>
const mockUpdateAudioConfig = audioApi.updateAudioConfig as jest.MockedFunction<typeof audioApi.updateAudioConfig>
const mockGetAudioConfigCredentials = audioApi.getAudioConfigCredentials as jest.MockedFunction<
  typeof audioApi.getAudioConfigCredentials
>
const mockDeleteAudioConfig = audioApi.deleteAudioConfig as jest.MockedFunction<typeof audioApi.deleteAudioConfig>
const mockSetPrimaryAudioConfig = audioApi.setPrimaryAudioConfig as jest.MockedFunction<typeof audioApi.setPrimaryAudioConfig>
const mockToggleAudioConfig = audioApi.toggleAudioConfig as jest.MockedFunction<typeof audioApi.toggleAudioConfig>
const mockTestAudioConnection = audioApi.testAudioConnection as jest.MockedFunction<typeof audioApi.testAudioConnection>
const mockTestAudioGeneration = audioApi.testAudioGeneration as jest.MockedFunction<typeof audioApi.testAudioGeneration>
const mockFetchAudioAsBlobUrl = audioApi.fetchAudioAsBlobUrl as jest.MockedFunction<typeof audioApi.fetchAudioAsBlobUrl>

const mockProviders = [
  {
    id: 'elevenlabs',
    name: 'ElevenLabs',
    voices: [{ id: 'adam', name: 'Adam' }],
    models: [{ id: 'eleven_multilingual_v2', name: 'Multilingual v2', free: true }],
  },
  { id: 'aws_polly', name: 'AWS Polly' },
  { id: 'noiz_ai', name: 'Noiz.ai', voices: [{ id: 'v1', name: 'Voz 1' }] },
  { id: 'melo_tts', name: 'MeloTTS' },
]

const mockConfig: audioApi.AudioConfig = {
  id: 'cfg-1',
  provider_id: 'elevenlabs',
  display_name: 'Minha Config',
  is_enabled: true,
  is_primary: true,
  voice_settings: {},
  custom_settings: {},
}

describe('AudioConfigs', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockListAudioProviders.mockResolvedValue({ providers: mockProviders })
    mockListAudioConfigs.mockResolvedValue([mockConfig])
    // Mock Audio for test audio playback
    window.HTMLMediaElement.prototype.play = jest.fn().mockResolvedValue(undefined)
    Object.defineProperty(window, 'URL', {
      value: { createObjectURL: jest.fn(() => 'blob:mock'), revokeObjectURL: jest.fn() },
      writable: true,
    })
  })

  it('shows loading then list of configs', async () => {
    render(<AudioConfigs />)
    expect(screen.getByText(/Carregando configurações/)).toBeInTheDocument()
    await waitFor(() => {
      expect(mockListAudioProviders).toHaveBeenCalled()
      expect(mockListAudioConfigs).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByText('Minha Config')).toBeInTheDocument()
    })
  })

  it('shows error message when fetch fails', async () => {
    mockListAudioProviders.mockRejectedValueOnce(new Error('Network error'))
    render(<AudioConfigs />)
    await waitFor(() => {
      expect(screen.getByText(/Erro ao carregar configurações/)).toBeInTheDocument()
    })
  })

  it('opens add form when clicking add button', async () => {
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Adicionar configuração'))
    await waitFor(() => {
      expect(screen.getByText('Nova configuração de áudio')).toBeInTheDocument()
      expect(screen.getByText('Provedor')).toBeInTheDocument()
    })
  })

  it('shows provider select and credentials for elevenlabs in add form', async () => {
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Adicionar configuração'))
    await waitFor(() => expect(screen.getByText('Provedor')).toBeInTheDocument())
    const select = document.querySelector('select')
    expect(select).toBeInTheDocument()
    fireEvent.change(select!, { target: { value: 'elevenlabs' } })
    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Cole o voice_id da sua conta ElevenLabs/)).toBeInTheDocument()
    })
  })

  it('calls createAudioConfig when saving new config with valid data', async () => {
    mockCreateAudioConfig.mockResolvedValueOnce(mockConfig)
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Adicionar configuração'))
    await waitFor(() => expect(screen.getByText('Provedor')).toBeInTheDocument())
    fireEvent.change(document.querySelector('select')!, { target: { value: 'elevenlabs' } })
    await waitFor(() => expect(screen.getByPlaceholderText(/Cole o voice_id/)).toBeInTheDocument())
    const apiKeyInput = document.querySelector('input[type="password"]') || document.querySelectorAll('input')[1]
    const voiceInput = screen.getByPlaceholderText(/Cole o voice_id/)
    fireEvent.change(apiKeyInput!, { target: { value: 'sk-test' } })
    fireEvent.change(voiceInput, { target: { value: 'adam' } })
    const saveBtn = screen.getByRole('button', { name: 'Salvar' })
    expect(saveBtn).not.toBeDisabled()
    fireEvent.click(saveBtn)
    await waitFor(() => expect(mockCreateAudioConfig).toHaveBeenCalled())
  })

  it('opens edit form and loads credentials when editing', async () => {
    mockGetAudioConfigCredentials.mockResolvedValueOnce({
      ...mockConfig,
      credentials: { api_key: 'sk-secret' },
      voice_id: 'adam',
      voice_settings: { model_id: 'eleven_multilingual_v2' },
    })
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByTitle('Editar'))
    await waitFor(() => expect(mockGetAudioConfigCredentials).toHaveBeenCalledWith('cfg-1'))
  })

  it('calls updateAudioConfig when saving edit', async () => {
    mockGetAudioConfigCredentials.mockResolvedValue({
      ...mockConfig,
      credentials: { api_key: 'sk-x' },
      voice_id: 'adam',
      voice_settings: {},
    })
    mockUpdateAudioConfig.mockResolvedValueOnce({ ...mockConfig, display_name: 'Updated' })
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByTitle('Editar'))
    await waitFor(() => expect(screen.getByDisplayValue('Minha Config')).toBeInTheDocument())
    fireEvent.change(screen.getByDisplayValue('Minha Config'), { target: { value: 'Updated' } })
    fireEvent.click(screen.getByRole('button', { name: 'Atualizar' }))
    await waitFor(() => expect(mockUpdateAudioConfig).toHaveBeenCalledWith('cfg-1', expect.any(Object)))
  })

  it('opens delete modal and calls deleteAudioConfig on confirm', async () => {
    mockDeleteAudioConfig.mockResolvedValueOnce(undefined)
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByTitle('Excluir'))
    await waitFor(() => expect(screen.getByText('Excluir esta configuração?')).toBeInTheDocument())
    const dialog = screen.getByRole('dialog')
    const confirmDeleteBtn = within(dialog).getByRole('button', { name: 'Excluir' })
    fireEvent.click(confirmDeleteBtn)
    await waitFor(() => expect(mockDeleteAudioConfig).toHaveBeenCalled())
  })

  it('calls setPrimaryAudioConfig when setting primary', async () => {
    mockListAudioConfigs.mockResolvedValueOnce([
      { ...mockConfig, is_primary: false },
      { ...mockConfig, id: 'cfg-2', display_name: 'Outra', is_primary: true },
    ])
    mockSetPrimaryAudioConfig.mockResolvedValueOnce({ id: 'cfg-1', is_primary: true })
    render(<AudioConfigs />)
    await waitFor(() => {
      expect(screen.getByText('Minha Config')).toBeInTheDocument()
      expect(screen.getByText('Outra')).toBeInTheDocument()
    })
    const setPrimaryBtns = screen.getAllByTitle('Definir como padrão')
    fireEvent.click(setPrimaryBtns[0])
    await waitFor(() => expect(mockSetPrimaryAudioConfig).toHaveBeenCalled())
  })

  it('calls toggleAudioConfig when toggling config', async () => {
    mockToggleAudioConfig.mockResolvedValueOnce({ id: 'cfg-1', is_enabled: false })
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByTitle('Desativar'))
    await waitFor(() => expect(mockToggleAudioConfig).toHaveBeenCalledWith('cfg-1'))
  })

  it('calls testAudioConnection and shows result', async () => {
    mockTestAudioConnection.mockResolvedValueOnce({ success: true, message: 'Conectado' })
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Adicionar configuração'))
    await waitFor(() => expect(document.querySelector('select')).toBeInTheDocument())
    fireEvent.change(document.querySelector('select')!, { target: { value: 'elevenlabs' } })
    await waitFor(() => expect(screen.getByRole('button', { name: 'Testar conexão' })).toBeInTheDocument())
    const apiKeyInput = document.querySelector('input[type="password"]') || document.querySelectorAll('input')[1]
    fireEvent.change(apiKeyInput!, { target: { value: 'sk-test' } })
    fireEvent.click(screen.getByRole('button', { name: 'Testar conexão' }))
    await waitFor(() => expect(mockTestAudioConnection).toHaveBeenCalled())
  })

  it('calls testAudioGeneration and fetchAudioAsBlobUrl for test audio', async () => {
    mockTestAudioGeneration.mockResolvedValueOnce({
      download_url: '/api/audio/out.mp3',
      file_path: '/tmp/out.mp3',
      provider: 'elevenlabs',
    })
    mockFetchAudioAsBlobUrl.mockResolvedValueOnce('blob:mock-url')
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Adicionar configuração'))
    await waitFor(() => expect(document.querySelector('select')).toBeInTheDocument())
    fireEvent.change(document.querySelector('select')!, { target: { value: 'elevenlabs' } })
    await waitFor(() => expect(screen.getByRole('button', { name: 'Gerar áudio de teste' })).toBeInTheDocument())
    const apiKeyInput = document.querySelector('input[type="password"]') || document.querySelectorAll('input')[1]
    fireEvent.change(apiKeyInput!, { target: { value: 'sk-x' } })
    fireEvent.change(screen.getByPlaceholderText(/Cole o voice_id/), { target: { value: 'adam' } })
    fireEvent.click(screen.getByRole('button', { name: 'Gerar áudio de teste' }))
    await waitFor(() => expect(mockTestAudioGeneration).toHaveBeenCalled())
    await waitFor(() => expect(mockFetchAudioAsBlobUrl).toHaveBeenCalled())
  })

  it('shows validation error when saving without voice_id for elevenlabs', async () => {
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Adicionar configuração'))
    await waitFor(() => expect(document.querySelector('select')).toBeInTheDocument())
    fireEvent.change(document.querySelector('select')!, { target: { value: 'elevenlabs' } })
    await waitFor(() => expect(screen.getByPlaceholderText(/Cole o voice_id/)).toBeInTheDocument())
    const apiKeyInput = document.querySelector('input[type="password"]') || document.querySelectorAll('input')[1]
    fireEvent.change(apiKeyInput!, { target: { value: 'sk-test' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))
    await waitFor(() => expect(screen.getByText('Voice ID é obrigatório para ElevenLabs')).toBeInTheDocument())
  })

  it('closes add form on cancel', async () => {
    render(<AudioConfigs />)
    await waitFor(() => expect(screen.getByText('Minha Config')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Adicionar configuração'))
    await waitFor(() => expect(screen.getByText('Cancelar')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
    await waitFor(() => expect(screen.queryByText('Nova configuração de áudio')).not.toBeInTheDocument())
  })
})
