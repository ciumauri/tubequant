import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { MusicStudioMixer } from '@/components/dashboard/music-studio-mixer'
import * as musicApi from '@/lib/api/music'

jest.mock('@/lib/api/music')
jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(),
}))
jest.mock('@/lib/utils/toast', () => ({
  toast: { success: jest.fn(), error: jest.fn(), info: jest.fn(), warning: jest.fn() },
}))

const mockGenerateMusicKit = musicApi.generateMusicKit as jest.MockedFunction<typeof musicApi.generateMusicKit>
const mockGenerateAudioPrompt = musicApi.generateAudioPrompt as jest.MockedFunction<typeof musicApi.generateAudioPrompt>

describe('MusicStudioMixer', () => {
  const mockOnKitGenerated = jest.fn()

  beforeEach(() => {
    jest.clearAllMocks()
    mockGenerateAudioPrompt.mockResolvedValue({ prompt: 'Lofi warm', instrumental: true })
  })

  it('renders genre select and generate button', () => {
    render(<MusicStudioMixer onKitGenerated={mockOnKitGenerated} />)
    expect(screen.getByRole('button', { name: /GERAR ÁLBUM VIRAL/i })).toBeInTheDocument()
    expect(screen.getByText(/Gênero base/i)).toBeInTheDocument()
  })

  it('renders energy and nostalgia sliders', () => {
    render(<MusicStudioMixer onKitGenerated={mockOnKitGenerated} />)
    expect(screen.getByText(/Energia/i)).toBeInTheDocument()
    expect(screen.getByText(/Nostalgia/i)).toBeInTheDocument()
  })

  it('calls generateAudioPrompt on mount', async () => {
    render(<MusicStudioMixer onKitGenerated={mockOnKitGenerated} />)
    await waitFor(() => expect(mockGenerateAudioPrompt).toHaveBeenCalled())
  })

  it('calls generateMusicKit and onKitGenerated on generate', async () => {
    const result = {
      tracks: [{ title: 'T1', audio_url: 'https://a.com/1.mp3', duration: 180 }],
      youtube_ready_txt: 'yt',
      seo_txt: 'seo',
      id: 'kit-1',
      created_at: '2026-01-01',
    }
    mockGenerateMusicKit.mockResolvedValue(result)
    render(<MusicStudioMixer onKitGenerated={mockOnKitGenerated} />)
    const btn = screen.getByRole('button', { name: /GERAR ÁLBUM|Gerar/i })
    fireEvent.click(btn)
    await waitFor(() => expect(mockGenerateMusicKit).toHaveBeenCalled())
    await waitFor(() => expect(mockOnKitGenerated).toHaveBeenCalledWith(expect.objectContaining({
      tracks: result.tracks,
      youtube_ready_txt: 'yt',
      seo_txt: 'seo',
      album_title: 'Mix 2026',
    })))
  })

  it('disables generate button during loading', async () => {
    mockGenerateMusicKit.mockImplementation(() => new Promise((r) => setTimeout(() => r({ tracks: [], youtube_ready_txt: '', seo_txt: '', id: '1', created_at: '' }), 5000)))
    render(<MusicStudioMixer onKitGenerated={mockOnKitGenerated} />)
    const btn = screen.getByRole('button', { name: /GERAR ÁLBUM|Gerar/i })
    fireEvent.click(btn)
    expect(btn).toBeDisabled()
  })
})
