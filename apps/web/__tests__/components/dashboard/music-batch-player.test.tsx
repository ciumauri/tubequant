import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { MusicBatchPlayer } from '@/components/dashboard/music-batch-player'
import * as musicApi from '@/lib/api/music'

jest.mock('@/lib/api/music')
jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(),
}))
jest.mock('@/lib/utils/toast', () => ({
  toast: { success: jest.fn(), error: jest.fn(), info: jest.fn(), warning: jest.fn() },
}))

const mockBuildKitZip = musicApi.buildKitZip as jest.MockedFunction<typeof musicApi.buildKitZip>

describe('MusicBatchPlayer', () => {
  const tracks = [
    { title: 'Track 1', audio_url: 'https://a.com/1.mp3', duration: 180 },
    { title: 'Track 2', audio_url: 'https://a.com/2.mp3', duration: 240 },
  ]

  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('returns null when tracks empty', () => {
    const { container } = render(
      <MusicBatchPlayer
        tracks={[]}
        youtubeReadyTxt=""
        seoTxt=""
        albumTitle="Test"
      />
    )
    expect(container.firstChild).toBeNull()
  })

  it('renders track list', () => {
    render(
      <MusicBatchPlayer
        tracks={tracks}
        youtubeReadyTxt=""
        seoTxt=""
        albumTitle="Album"
      />
    )
    expect(screen.getByText('Track 1')).toBeInTheDocument()
    expect(screen.getByText('Track 2')).toBeInTheDocument()
    expect(screen.getByText(/Faixas geradas|tracklist/i)).toBeInTheDocument()
  })

  it('renders download kit button', () => {
    render(
      <MusicBatchPlayer
        tracks={tracks}
        youtubeReadyTxt=""
        seoTxt=""
        albumTitle="Album"
      />
    )
    expect(screen.getByRole('button', { name: /Baixar Kit|download/i })).toBeInTheDocument()
  })

  it('calls buildKitZip on download click', async () => {
    const blob = new Blob(['zip'], { type: 'application/zip' })
    mockBuildKitZip.mockResolvedValue(blob)
    render(
      <MusicBatchPlayer
        tracks={tracks}
        youtubeReadyTxt="yt"
        seoTxt="seo"
        albumTitle="My Album"
      />
    )
    fireEvent.click(screen.getByRole('button', { name: /Baixar Kit|download/i }))
    await waitFor(() => expect(mockBuildKitZip).toHaveBeenCalledWith({
      tracks,
      youtube_ready_txt: 'yt',
      seo_txt: 'seo',
      album_title: 'My Album',
    }))
  })

  it('calls onRemixThis when Remix This clicked', () => {
    const onRemixThis = jest.fn()
    render(
      <MusicBatchPlayer
        tracks={tracks}
        youtubeReadyTxt=""
        seoTxt=""
        albumTitle="Album"
        onRemixThis={onRemixThis}
      />
    )
    const remixBtns = screen.getAllByRole('button').filter((b) => /Remix|remix/i.test(b.textContent ?? ''))
    expect(remixBtns.length).toBeGreaterThan(0)
    fireEvent.click(remixBtns[0])
    expect(onRemixThis).toHaveBeenCalledWith(tracks[0])
  })

  it('shows play button for each track', () => {
    render(
      <MusicBatchPlayer
        tracks={tracks}
        youtubeReadyTxt=""
        seoTxt=""
        albumTitle="Album"
      />
    )
    const playBtns = screen.getAllByRole('button', { name: /Reproduzir|Pausar/i })
    expect(playBtns.length).toBeGreaterThanOrEqual(2)
  })
})
