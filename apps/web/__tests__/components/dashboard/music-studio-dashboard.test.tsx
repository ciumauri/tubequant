import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { MusicStudioDashboard } from '@/components/dashboard/music-studio-dashboard'
import * as musicApi from '@/lib/api/music'

jest.mock('@/lib/api/music')
jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(),
}))
jest.mock('@/lib/utils/toast', () => ({
  toast: { success: jest.fn(), error: jest.fn(), info: jest.fn(), warning: jest.fn() },
}))

const mockGetMusicKits = musicApi.getMusicKits as jest.MockedFunction<typeof musicApi.getMusicKits>
const mockDeleteMusicKit = musicApi.deleteMusicKit as jest.MockedFunction<typeof musicApi.deleteMusicKit>

describe('MusicStudioDashboard', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetMusicKits.mockResolvedValue({ kits: [] })
  })

  it('renders mixer and remix section', async () => {
    render(<MusicStudioDashboard />)
    await waitFor(() => expect(mockGetMusicKits).toHaveBeenCalled())
    expect(screen.getByText('Estação de Remix')).toBeInTheDocument()
  })

  it('shows loading state initially', () => {
    mockGetMusicKits.mockImplementation(() => new Promise(() => {}))
    render(<MusicStudioDashboard />)
    expect(document.querySelector('.animate-spin')).toBeInTheDocument()
  })

  it('shows albums list when kits exist', async () => {
    const kits = [
      {
        id: 'kit-1',
        album_title: 'Lofi Mix',
        tracks: [{ title: 'Track 1', audio_url: 'https://a.com/1.mp3', duration: 180 }],
        youtube_ready_txt: '',
        seo_txt: '',
        created_at: '2026-01-01',
      },
    ]
    mockGetMusicKits.mockResolvedValue({ kits })
    render(<MusicStudioDashboard />)
    await waitFor(() => expect(screen.getByText('Lofi Mix')).toBeInTheDocument())
    expect(screen.getByText('Álbuns gerados')).toBeInTheDocument()
  })

  it('selects first kit by default', async () => {
    const kits = [
      { id: 'k1', album_title: 'A', tracks: [], youtube_ready_txt: '', seo_txt: '', created_at: null },
      { id: 'k2', album_title: 'B', tracks: [], youtube_ready_txt: '', seo_txt: '', created_at: null },
    ]
    mockGetMusicKits.mockResolvedValue({ kits })
    render(<MusicStudioDashboard />)
    await waitFor(() => expect(screen.getByText('A')).toBeInTheDocument())
    expect(screen.getByText('B')).toBeInTheDocument()
  })

  it('removes remix kit on delete click', async () => {
    const kits = [
      {
        id: 'remix-123',
        album_title: 'Remix',
        tracks: [],
        youtube_ready_txt: '',
        seo_txt: '',
        created_at: null,
      },
    ]
    mockGetMusicKits.mockResolvedValue({ kits })
    render(<MusicStudioDashboard />)
    await waitFor(() => expect(screen.getByText('Remix')).toBeInTheDocument())
    const removeBtn = screen.getByRole('button', { name: /Remover álbum/i })
    fireEvent.click(removeBtn)
    await waitFor(() => expect(screen.queryByText('Remix')).not.toBeInTheDocument())
    expect(mockDeleteMusicKit).not.toHaveBeenCalled()
  })

  it('calls deleteMusicKit for non-remix kit', async () => {
    mockDeleteMusicKit.mockResolvedValue(undefined)
    const kits = [
      {
        id: 'kit-real',
        album_title: 'Real Album',
        tracks: [],
        youtube_ready_txt: '',
        seo_txt: '',
        created_at: '2026-01-01',
      },
    ]
    mockGetMusicKits.mockResolvedValue({ kits })
    render(<MusicStudioDashboard />)
    await waitFor(() => expect(screen.getByText('Real Album')).toBeInTheDocument())
    const removeBtn = screen.getByRole('button', { name: /Remover álbum/i })
    fireEvent.click(removeBtn)
    await waitFor(() => expect(mockDeleteMusicKit).toHaveBeenCalledWith('kit-real'))
  })
})
