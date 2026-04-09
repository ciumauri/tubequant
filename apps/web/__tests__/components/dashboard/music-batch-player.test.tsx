import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { MusicBatchPlayer } from '@/components/dashboard/music-batch-player'
import * as musicApi from '@/lib/api/music'
import { toast } from '@/lib/utils/toast'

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
    global.Audio = jest.fn().mockImplementation(() => ({
      pause: jest.fn(),
      play: jest.fn().mockResolvedValue(undefined),
      addEventListener: jest.fn(),
      onended: null as (() => void) | null,
      currentTime: 0,
      duration: 180,
      paused: false,
    })) as unknown as typeof Audio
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

  it('pausa quando clica de novo no mesmo track (ainda em reprodução)', () => {
    const pause = jest.fn()
    global.Audio = jest.fn().mockImplementation(() => ({
      pause,
      play: jest.fn().mockResolvedValue(undefined),
      addEventListener: jest.fn(),
      onended: null,
      currentTime: 0,
      duration: 60,
      paused: false,
    })) as unknown as typeof Audio
    render(
      <MusicBatchPlayer tracks={tracks} youtubeReadyTxt="" seoTxt="" albumTitle="A" />
    )
    const playBtns = screen.getAllByRole('button', { name: /Reproduzir|Pausar/i })
    fireEvent.click(playBtns[0])
    fireEvent.click(playBtns[0])
    expect(pause).toHaveBeenCalled()
  })

  it('mostra seek bar ao reproduzir e atualiza posição', async () => {
    let timeListener: (() => void) | null = null
    let durListener: (() => void) | null = null
    const audioStub = {
      pause: jest.fn(),
      play: jest.fn().mockResolvedValue(undefined),
      addEventListener: jest.fn((ev: string, fn: () => void) => {
        if (ev === 'timeupdate') timeListener = fn
        if (ev === 'durationchange') durListener = fn
      }),
      onended: null as (() => void) | null,
      currentTime: 12,
      duration: 180,
      paused: false,
    }
    global.Audio = jest.fn().mockImplementation(() => audioStub) as unknown as typeof Audio
    render(
      <MusicBatchPlayer tracks={tracks} youtubeReadyTxt="" seoTxt="" albumTitle="A" />
    )
    const playBtns = screen.getAllByRole('button', { name: /Reproduzir|Pausar/i })
    fireEvent.click(playBtns[0])
    timeListener?.()
    durListener?.()
    const slider = await screen.findByRole('slider', { name: /Posição da faixa/i })
    fireEvent.mouseDown(slider)
    fireEvent.change(slider, { target: { value: '30' } })
    fireEvent.mouseUp(slider)
    expect(slider).toBeInTheDocument()
    expect(audioStub.addEventListener).toHaveBeenCalledWith(
      'timeupdate',
      expect.any(Function)
    )
  })

  it('toast de erro quando play falha', async () => {
    global.Audio = jest.fn().mockImplementation(() => ({
      pause: jest.fn(),
      play: jest.fn().mockRejectedValue(new Error('nop')),
      addEventListener: jest.fn(),
      onended: null,
      currentTime: 0,
      duration: 60,
      paused: false,
    })) as unknown as typeof Audio
    render(
      <MusicBatchPlayer tracks={tracks} youtubeReadyTxt="" seoTxt="" albumTitle="A" />
    )
    fireEvent.click(screen.getAllByRole('button', { name: /Reproduzir/i })[0])
    await waitFor(() => expect(toast.error).toHaveBeenCalled())
  })

  it('toast de erro quando ZIP falha', async () => {
    mockBuildKitZip.mockRejectedValue(new Error('zip fail'))
    render(
      <MusicBatchPlayer tracks={tracks} youtubeReadyTxt="y" seoTxt="s" albumTitle="A" />
    )
    fireEvent.click(screen.getByRole('button', { name: /Baixar Kit|download/i }))
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('zip fail'))
  })

  it('mostra link Download por faixa', () => {
    render(
      <MusicBatchPlayer tracks={tracks} youtubeReadyTxt="" seoTxt="" albumTitle="A" />
    )
    const links = screen.getAllByRole('link', { name: /Download/i })
    expect(links.length).toBeGreaterThanOrEqual(2)
  })

  it('download ZIP bem-sucedido dispara click no link e toast de sucesso', async () => {
    const blob = new Blob(['z'], { type: 'application/zip' })
    mockBuildKitZip.mockResolvedValue(blob)
    const urlPoly = globalThis.URL as typeof URL & { createObjectURL?: (b: Blob) => string; revokeObjectURL?: (u: string) => void }
    const prevC = urlPoly.createObjectURL
    const prevR = urlPoly.revokeObjectURL
    const createMock = jest.fn(() => 'blob:zip')
    const revokeMock = jest.fn()
    urlPoly.createObjectURL = createMock
    urlPoly.revokeObjectURL = revokeMock
    const clickSpy = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    render(
      <MusicBatchPlayer tracks={tracks} youtubeReadyTxt="y" seoTxt="s" albumTitle="My Album" />
    )
    fireEvent.click(screen.getByRole('button', { name: /Baixar Kit|download/i }))
    await waitFor(() => {
      expect(createMock).toHaveBeenCalledWith(blob)
      expect(clickSpy).toHaveBeenCalled()
      expect(toast.success).toHaveBeenCalled()
    })
    urlPoly.createObjectURL = prevC
    urlPoly.revokeObjectURL = prevR
    clickSpy.mockRestore()
  })

  it('troca de faixa ao dar play em outra track', () => {
    const instances: { pause: jest.Mock }[] = []
    global.Audio = jest.fn().mockImplementation(() => {
      const inst = { pause: jest.fn(), play: jest.fn().mockResolvedValue(undefined), addEventListener: jest.fn(), onended: null, currentTime: 0, duration: 60, paused: false }
      instances.push(inst)
      return inst
    }) as unknown as typeof Audio
    render(
      <MusicBatchPlayer tracks={tracks} youtubeReadyTxt="" seoTxt="" albumTitle="A" />
    )
    const playBtns = screen.getAllByRole('button', { name: /Reproduzir/i })
    fireEvent.click(playBtns[0])
    fireEvent.click(playBtns[1])
    expect(instances[0].pause).toHaveBeenCalled()
  })
})
