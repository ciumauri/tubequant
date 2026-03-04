import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import { VideoSearchLive } from '@/components/dashboard/video-search-live'
import * as dashboardApi from '@/lib/api/dashboard'
import * as starterApi from '@/lib/api/starter'

jest.mock('@/lib/api/dashboard')
jest.mock('@/lib/api/starter')
jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(() => ({ locale: 'pt-BR', setLocale: jest.fn() })),
}))

const mockUseSearchParams = jest.fn(() => new URLSearchParams())
jest.mock('next/navigation', () => ({
  useSearchParams: () => mockUseSearchParams(),
}))

const mockSearchVideosLive = dashboardApi.searchVideosLive as jest.MockedFunction<
  typeof dashboardApi.searchVideosLive
>
const mockIncrementValidationSearch = starterApi.incrementValidationSearch as jest.MockedFunction<
  typeof starterApi.incrementValidationSearch
>
const mockToggleOutlierFavorite = starterApi.toggleOutlierFavorite as jest.MockedFunction<
  typeof starterApi.toggleOutlierFavorite
>

const mockVideo: dashboardApi.ScrapedVideoItem = {
  video_id: 'abc123',
  title: 'Como investir com pouco dinheiro',
  view_count_text: '760.186 visualizações',
  view_count: 760186,
  channel_title: 'O Primo Rico',
  thumbnail_url: 'https://img.youtube.com/vi/abc123/mqdefault.jpg',
  source: 'investir',
  country: 'BR',
  scraped_at: null,
  magic_score: 79,
  is_outlier: true,
  is_favorited: false,
  is_short: false,
}

const mockVideoShort: dashboardApi.ScrapedVideoItem = {
  ...mockVideo,
  video_id: 'short456',
  title: 'Shorts viral',
  is_short: true,
  is_outlier: false,
}

describe('VideoSearchLive', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockUseSearchParams.mockReturnValue(new URLSearchParams())
  })

  it('renders filters section and search input', () => {
    render(<VideoSearchLive />)

    expect(screen.getByText('Filtros')).toBeInTheDocument()
    expect(screen.getByLabelText(/Buscar vídeos/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/investir com pouco dinheiro/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Buscar/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/País/i)).toBeInTheDocument()
  })

  it('renders filter type select with options', () => {
    render(<VideoSearchLive />)

    const selects = screen.getAllByRole('combobox')
    const filterTypeSelect = selects.find((s) => s.querySelector('option[value="all"]')) ?? selects[0]
    expect(filterTypeSelect).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /Todos/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /Só vídeos longos/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /Só Shorts/i })).toBeInTheDocument()
  })

  it('renders min and max views inputs', () => {
    render(<VideoSearchLive />)

    expect(screen.getByPlaceholderText('ex: 1000')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('ex: 1000000')).toBeInTheDocument()
  })

  it('search button is disabled when input is empty', () => {
    render(<VideoSearchLive />)

    const searchBtn = screen.getByRole('button', { name: /Buscar/i })
    expect(searchBtn).toBeDisabled()
  })

  it('calls searchVideosLive when user clicks Buscar', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive />)

    const input = screen.getByPlaceholderText(/investir com pouco dinheiro/i)
    await userEvent.type(input, 'investir')

    const searchBtn = screen.getByRole('button', { name: /Buscar/i })
    await userEvent.click(searchBtn)

    await waitFor(() => {
      expect(mockSearchVideosLive).toHaveBeenCalledWith(
        'investir',
        expect.objectContaining({
          country: 'BR',
          limit: 50,
          search_type: undefined,
        })
      )
    })
  })

  it('calls searchVideosLive on Enter key', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive />)

    const input = screen.getByPlaceholderText(/investir com pouco dinheiro/i)
    await userEvent.type(input, 'keyword{Enter}')

    await waitFor(() => {
      expect(mockSearchVideosLive).toHaveBeenCalledWith(
        'keyword',
        expect.any(Object)
      )
    })
  })

  it('displays loading state during search', async () => {
    mockSearchVideosLive.mockImplementation(
      () => new Promise((resolve) => setTimeout(() => resolve({ videos: [], next_token: null }), 100))
    )

    render(<VideoSearchLive />)

    const input = screen.getByPlaceholderText(/investir com pouco dinheiro/i)
    await userEvent.type(input, 'test')

    const searchBtn = screen.getByRole('button', { name: /Buscar/i })
    fireEvent.click(searchBtn)

    expect(screen.getByText(/Buscando no YouTube/i)).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.queryByText(/Buscando no YouTube/i)).not.toBeInTheDocument()
    })
  })

  it('displays videos after successful search', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive />)

    const input = screen.getByPlaceholderText(/investir com pouco dinheiro/i)
    await userEvent.type(input, 'investir')

    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText('Como investir com pouco dinheiro')).toBeInTheDocument()
      expect(screen.getByText('O Primo Rico')).toBeInTheDocument()
      expect(screen.getByText('760.186 visualizações')).toBeInTheDocument()
    })
  })

  it('displays Magic Score with MS suffix', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText(/Magic Score - 79/)).toBeInTheDocument()
    })
  })

  it('displays OUTLIER badge when video is outlier', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText('🔥 OUTLIER')).toBeInTheDocument()
    })
  })

  it('displays SHORTS badge when video is short', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideoShort], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText('SHORTS')).toBeInTheDocument()
    })
  })

  it('displays no results message when search returns empty', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'xyz123')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText(/Nenhum resultado para "xyz123"/)).toBeInTheDocument()
    })
  })

  it('displays error when search fails', async () => {
    mockSearchVideosLive.mockRejectedValue(new Error('API Error'))

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText('API Error')).toBeInTheDocument()
    })
  })

  it('sends filters when searching', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [], next_token: null })

    render(<VideoSearchLive />)

    // First combobox is filter type (all/videos/shorts)
    const filterTypeSelect = screen.getAllByRole('combobox')[0]
    await userEvent.selectOptions(filterTypeSelect, 'videos')
    await userEvent.type(screen.getByPlaceholderText('ex: 1000'), '10000')
    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(mockSearchVideosLive).toHaveBeenCalledWith(
        'test',
        expect.objectContaining({
          search_type: 'videos',
          min_views: 10000,
        })
      )
    })
  })

  it('displays scraped count when videos loaded', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText(/1 vídeo\(s\) raspado\(s\)/)).toBeInTheDocument()
    })
  })

  it('displays Load more button when next_token exists', async () => {
    mockSearchVideosLive.mockResolvedValue({
      videos: [mockVideo],
      next_token: 'token123',
    })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Carregar mais/i })).toBeInTheDocument()
    })
  })

  it('loads more videos when Load more is clicked', async () => {
    mockSearchVideosLive
      .mockResolvedValueOnce({
        videos: [mockVideo],
        next_token: 'token123',
      })
      .mockResolvedValueOnce({
        videos: [{ ...mockVideo, video_id: 'def456', title: 'Segundo vídeo' }],
        next_token: null,
      })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText('Como investir com pouco dinheiro')).toBeInTheDocument()
    })

    await userEvent.click(screen.getByRole('button', { name: /Carregar mais/i }))

    await waitFor(() => {
      expect(mockSearchVideosLive).toHaveBeenLastCalledWith(
        'test',
        expect.objectContaining({ continuation: 'token123' })
      )
      expect(screen.getByText('Segundo vídeo')).toBeInTheDocument()
    })
  })

  it('video card links to YouTube', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      const link = screen.getByRole('link', { name: /Como investir com pouco dinheiro/i })
      expect(link).toHaveAttribute('href', 'https://www.youtube.com/watch?v=abc123')
      expect(link).toHaveAttribute('target', '_blank')
    })
  })

  it('shows Ver no YouTube when no launchId', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText(/Ver no YouTube/)).toBeInTheDocument()
    })
  })

  it('triggers search on mount when initialQuery is provided', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive initialQuery="investir com pouco dinheiro" />)

    await waitFor(() => {
      expect(mockSearchVideosLive).toHaveBeenCalledWith(
        'investir com pouco dinheiro',
        expect.objectContaining({ country: 'BR' })
      )
    })
  })

  it('calls incrementValidationSearch when launchId and search succeeds', async () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams('launch_id=launch-123'))

    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })
    mockIncrementValidationSearch.mockResolvedValue({ searches_count: 1 })

    render(<VideoSearchLive initialQuery="test" />)

    await waitFor(() => {
      expect(mockIncrementValidationSearch).toHaveBeenCalledWith('launch-123')
    })
  })

  it('shows favorite button when launchId is present', async () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams('launch_id=launch-123'))

    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })

    render(<VideoSearchLive initialQuery="test" />)

    await waitFor(() => {
      expect(screen.getByTitle(/Favoritar/)).toBeInTheDocument()
    })
  })

  it('calls toggleOutlierFavorite when favorite button clicked', async () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams('launch_id=launch-123'))

    mockSearchVideosLive
      .mockResolvedValueOnce({ videos: [mockVideo], next_token: null })
      .mockResolvedValueOnce({ videos: [{ ...mockVideo, is_favorited: true }], next_token: null })

    mockToggleOutlierFavorite.mockResolvedValue({ is_favorited: true })

    render(<VideoSearchLive initialQuery="test" />)

    await waitFor(() => {
      expect(screen.getByTitle(/Favoritar/)).toBeInTheDocument()
    })

    await userEvent.click(screen.getByTitle(/Favoritar/))

    await waitFor(() => {
      expect(mockToggleOutlierFavorite).toHaveBeenCalledWith('launch-123', 'abc123')
    })
  })

  it('country select defaults to BR', () => {
    render(<VideoSearchLive />)

    const countrySelect = screen.getByLabelText(/País/i)
    expect(countrySelect).toHaveValue('BR')
  })

  it('can change country', async () => {
    mockSearchVideosLive.mockResolvedValue({ videos: [], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.selectOptions(screen.getByLabelText(/País/i), 'US')
    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(mockSearchVideosLive).toHaveBeenCalledWith(
        'test',
        expect.objectContaining({ country: 'US' })
      )
    })
  })

  it('does not show Magic Score when null', async () => {
    const videoNoMagic = { ...mockVideo, magic_score: null }
    mockSearchVideosLive.mockResolvedValue({ videos: [videoNoMagic], next_token: null })

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText('Como investir com pouco dinheiro')).toBeInTheDocument()
    })

    expect(screen.queryByText(/Magic Score -/)).not.toBeInTheDocument()
  })

  it('displays generic error when non-Error is thrown', async () => {
    mockSearchVideosLive.mockRejectedValue('string error')

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText('Erro')).toBeInTheDocument()
    })
  })

  it('handles incrementValidationSearch failure gracefully on search', async () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams('launch_id=launch-123'))
    mockSearchVideosLive.mockResolvedValue({ videos: [mockVideo], next_token: null })
    mockIncrementValidationSearch.mockRejectedValue(new Error('Validation failed'))

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByText('Como investir com pouco dinheiro')).toBeInTheDocument()
    })
    expect(screen.queryByText('Validation failed')).not.toBeInTheDocument()
  })

  it('handles load more error', async () => {
    mockSearchVideosLive
      .mockResolvedValueOnce({
        videos: [mockVideo],
        next_token: 'token123',
      })
      .mockRejectedValueOnce(new Error('Load more failed'))

    render(<VideoSearchLive />)

    await userEvent.type(screen.getByPlaceholderText(/investir com pouco dinheiro/i), 'test')
    await userEvent.click(screen.getByRole('button', { name: /Buscar/i }))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Carregar mais/i })).toBeInTheDocument()
    })

    await userEvent.click(screen.getByRole('button', { name: /Carregar mais/i }))

    await waitFor(() => {
      expect(screen.getByText('Load more failed')).toBeInTheDocument()
    })
  })
})
