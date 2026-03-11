import React, { Suspense } from 'react'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { KeywordAnalyzer } from '@/components/dashboard/keyword-analyzer'
import * as dashboardApi from '@/lib/api/dashboard'
import * as starterApi from '@/lib/api/starter'

jest.mock('@/lib/api/dashboard')
jest.mock('@/lib/api/starter')
jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(() => ({ locale: 'pt-BR', setLocale: jest.fn() })),
}))

const mockPush = jest.fn()
const mockUseSearchParams = jest.fn(() => new URLSearchParams())
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush }),
  useSearchParams: () => mockUseSearchParams(),
}))

const mockSuggestKeywords = dashboardApi.suggestKeywords as jest.MockedFunction<typeof dashboardApi.suggestKeywords>
const mockGetTrendingSeeds = dashboardApi.getTrendingSeeds as jest.MockedFunction<typeof dashboardApi.getTrendingSeeds>
const mockListLaunches = starterApi.listLaunches as jest.MockedFunction<typeof starterApi.listLaunches>
const mockGetKeywordFavorites = starterApi.getKeywordFavorites as jest.MockedFunction<typeof starterApi.getKeywordFavorites>
const mockToggleKeywordFavorite = starterApi.toggleKeywordFavorite as jest.MockedFunction<typeof starterApi.toggleKeywordFavorite>

function renderKeywordAnalyzer() {
  return render(
    <Suspense fallback={<div>Carregando...</div>}>
      <KeywordAnalyzer />
    </Suspense>
  )
}

describe('KeywordAnalyzer', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockUseSearchParams.mockReturnValue(new URLSearchParams())
    mockListLaunches.mockResolvedValue({ launches: [], active_launch_id: null })
    mockGetTrendingSeeds.mockResolvedValue({ brasil: [], global: [] })
    mockGetKeywordFavorites.mockResolvedValue([])
    mockSuggestKeywords.mockResolvedValue({ keywords: [] })
  })

  it('renders seed input and Modo Global toggle', async () => {
    renderKeywordAnalyzer()
    await waitFor(() => {
      expect(mockListLaunches).toHaveBeenCalled()
    })
    expect(screen.getByLabelText(/Termo-semente/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/Inteligência Artificial|Investimentos/i)).toBeInTheDocument()
    expect(screen.getByRole('switch', { name: /Modo Global/i })).toBeInTheDocument()
  })

  it('renders country select and analyze action', async () => {
    renderKeywordAnalyzer()
    await waitFor(() => {
      expect(mockListLaunches).toHaveBeenCalled()
    })
    expect(screen.getByLabelText(/País/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Analisar demanda/i })).toBeInTheDocument()
  })

  it('shows OFF label when global mode is off', async () => {
    renderKeywordAnalyzer()
    await waitFor(() => {
      expect(screen.getByText(/OFF|Brasil/i)).toBeInTheDocument()
    })
  })

  it('calls suggestKeywords when user submits analyze', async () => {
    mockSuggestKeywords.mockResolvedValue({
      keywords: [
        { keyword: 'test keyword', volume_score: 50, frequency: 1, trends_score: null, opportunity_score: null, estimated_cpm_usd: null },
      ],
    })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    const input = screen.getByLabelText(/Termo-semente/i)
    fireEvent.change(input, { target: { value: 'investimentos' } })
    fireEvent.click(screen.getByRole('button', { name: /Analisar demanda/i }))
    await waitFor(() => expect(mockSuggestKeywords).toHaveBeenCalledWith('investimentos', expect.any(Object)))
    await waitFor(() => expect(screen.getByText('test keyword')).toBeInTheDocument())
  })

  it('analyze button is disabled when seed is empty', async () => {
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    expect(screen.getByRole('button', { name: /Analisar demanda/i })).toBeDisabled()
  })

  it('toggles global mode via switch', async () => {
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    const switchEl = screen.getByRole('switch', { name: /Modo Global/i })
    expect(switchEl).toBeInTheDocument()
    fireEvent.click(switchEl)
    await waitFor(() => expect(screen.getByText(/CPM estimado em dólar/i)).toBeInTheDocument())
  })

  it('shows error when suggestKeywords fails', async () => {
    mockSuggestKeywords.mockRejectedValueOnce(new Error('API error'))
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    const input = screen.getByLabelText(/Termo-semente/i)
    fireEvent.change(input, { target: { value: 'test' } })
    fireEvent.click(screen.getByRole('button', { name: /Analisar demanda/i }))
    await waitFor(() => expect(screen.getByText('API error')).toBeInTheDocument())
  })

  it('Expandir Sugestões appears after search and calls suggestKeywords with expand', async () => {
    mockSuggestKeywords
      .mockResolvedValueOnce({
        keywords: [
          { keyword: 'a', volume_score: 40, frequency: 1, trends_score: null, opportunity_score: null, estimated_cpm_usd: null },
        ],
      })
      .mockResolvedValueOnce({
        keywords: [
          { keyword: 'a', volume_score: 40, frequency: 1, trends_score: null, opportunity_score: null, estimated_cpm_usd: null },
          { keyword: 'b', volume_score: 50, frequency: 1, trends_score: null, opportunity_score: null, estimated_cpm_usd: null },
        ],
      })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    fireEvent.change(screen.getByLabelText(/Termo-semente/i), { target: { value: 'x' } })
    fireEvent.click(screen.getByRole('button', { name: /Analisar demanda/i }))
    await waitFor(() => expect(screen.getByText('a')).toBeInTheDocument())
    const expandBtns = screen.getAllByRole('button', { name: /Expandir A-Z|Expandir Sugestões/i })
    fireEvent.click(expandBtns[0])
    await waitFor(() => {
      expect(mockSuggestKeywords).toHaveBeenLastCalledWith('x', expect.objectContaining({ expand: true, max_suggestions: 100 }))
    })
    await waitFor(() => expect(screen.getByText('b')).toBeInTheDocument())
  })

  it('Enter key in seed input triggers analyze', async () => {
    mockSuggestKeywords.mockResolvedValue({ keywords: [] })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    const input = screen.getByLabelText(/Termo-semente/i)
    fireEvent.change(input, { target: { value: 'enter test' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await waitFor(() => expect(mockSuggestKeywords).toHaveBeenCalledWith('enter test', expect.any(Object)))
  })

  it('shows audience low message when avg score < 50', async () => {
    mockSuggestKeywords.mockResolvedValue({
      keywords: [
        { keyword: 'low', volume_score: 20, frequency: 1, trends_score: null, opportunity_score: null, estimated_cpm_usd: null },
      ],
    })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    fireEvent.change(screen.getByLabelText(/Termo-semente/i), { target: { value: 'x' } })
    fireEvent.click(screen.getByRole('button', { name: /Analisar demanda/i }))
    await waitFor(() => expect(screen.getByText(/Público moderado|mais específicos/i)).toBeInTheDocument())
  })

  it('shows CPM column and Ver vídeos button when results have estimated_cpm_usd', async () => {
    mockListLaunches.mockResolvedValue({ launches: [{ id: 'l1', name: 'L', target_market: 'GLOBAL', niche_name: null, is_archived: false }], active_launch_id: 'l1' })
    mockUseSearchParams.mockReturnValue(new URLSearchParams('launch_id=l1'))
    mockSuggestKeywords.mockResolvedValue({
      keywords: [
        { keyword: 'cpm kw', volume_score: 60, frequency: 2, trends_score: 30, opportunity_score: 72, estimated_cpm_usd: '~$10-$25', trend: 'up' as const },
      ],
    })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    fireEvent.change(screen.getByLabelText(/Termo-semente/i), { target: { value: 'money' } })
    fireEvent.click(screen.getByRole('switch', { name: /Modo Global/i }))
    fireEvent.click(screen.getByRole('button', { name: /Analisar demanda/i }))
    await waitFor(() => expect(screen.getByText('cpm kw')).toBeInTheDocument())
    expect(screen.getAllByText(/CPM est\.|CPM est/).length).toBeGreaterThan(0)
    const verVideosBtns = screen.getAllByRole('button', { name: /Ver vídeos/i })
    fireEvent.click(verVideosBtns[0])
    await waitFor(() => {
      expect(mockPush).toHaveBeenCalledWith(expect.stringMatching(/\/dashboard\/video-explorer\?.*q=.*cpm/))
    })
  })

  it('shows trending Brasil seeds and runs analysis on click', async () => {
    mockGetTrendingSeeds.mockResolvedValue({ brasil: ['investimentos 2024'], global: [] })
    mockSuggestKeywords.mockResolvedValue({
      keywords: [
        { keyword: 'investimentos 2024', volume_score: 50, frequency: 1, trends_score: null, opportunity_score: null, estimated_cpm_usd: null },
      ],
    })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockGetTrendingSeeds).toHaveBeenCalled())
    await waitFor(() => expect(screen.getByText('Brasil — tendências reais')).toBeInTheDocument())
    fireEvent.click(screen.getByText('investimentos 2024'))
    await waitFor(() => {
      expect(mockSuggestKeywords).toHaveBeenCalledWith('investimentos 2024', expect.any(Object))
    })
  })

  it('shows trending Global seeds when global mode on and runs analysis on click', async () => {
    mockGetTrendingSeeds.mockResolvedValue({ brasil: [], global: ['passive income'] })
    mockSuggestKeywords.mockResolvedValue({
      keywords: [
        { keyword: 'passive income', volume_score: 50, frequency: 1, trends_score: null, opportunity_score: null, estimated_cpm_usd: null },
      ],
    })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockGetTrendingSeeds).toHaveBeenCalled())
    fireEvent.click(screen.getByRole('switch', { name: /Modo Global/i }))
    await waitFor(() => expect(screen.getByText('Global (EUA/UK) — tendências reais')).toBeInTheDocument())
    fireEvent.click(screen.getByText('passive income'))
    await waitFor(() => {
      expect(mockSuggestKeywords).toHaveBeenCalledWith('passive income', expect.objectContaining({ global_mode: true }))
    })
  })

  it('shows Keywords Salvas section and remove button when launch has favorites', async () => {
    mockListLaunches.mockResolvedValue({
      launches: [{ id: 'launch-1', name: 'My Launch', target_market: 'BR', niche_name: null, is_archived: false }],
      active_launch_id: 'launch-1',
    })
    mockUseSearchParams.mockReturnValue(new URLSearchParams('launch_id=launch-1'))
    mockGetKeywordFavorites.mockResolvedValue([
      { keyword: 'saved one', volume_score: 50, frequency: 1, trends_score: null },
    ])
    mockToggleKeywordFavorite.mockResolvedValue({ is_favorited: false })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockGetKeywordFavorites).toHaveBeenCalled())
    await waitFor(() => expect(screen.getByText('Keywords Salvas')).toBeInTheDocument())
    expect(screen.getByText('saved one')).toBeInTheDocument()
    const removeBtn = screen.getByTitle(/Remover favorito/i)
    fireEvent.click(removeBtn)
    await waitFor(() => expect(mockToggleKeywordFavorite).toHaveBeenCalledWith('launch-1', 'saved one'))
  })

  it('clicking favorite star on a result row toggles favorite', async () => {
    mockListLaunches.mockResolvedValue({
      launches: [{ id: 'launch-1', name: 'L', target_market: 'BR', niche_name: null, is_archived: false }],
      active_launch_id: 'launch-1',
    })
    mockUseSearchParams.mockReturnValue(new URLSearchParams('launch_id=launch-1'))
    mockGetKeywordFavorites.mockResolvedValue([])
    mockSuggestKeywords.mockResolvedValue({
      keywords: [
        { keyword: 'to favor', volume_score: 55, frequency: 2, trends_score: null, opportunity_score: null, estimated_cpm_usd: null },
      ],
    })
    mockToggleKeywordFavorite.mockResolvedValue({ is_favorited: true })
    renderKeywordAnalyzer()
    await waitFor(() => expect(mockListLaunches).toHaveBeenCalled())
    fireEvent.change(screen.getByLabelText(/Termo-semente/i), { target: { value: 'test' } })
    fireEvent.click(screen.getByRole('button', { name: /Analisar demanda/i }))
    await waitFor(() => expect(screen.getByText('to favor')).toBeInTheDocument())
    const starBtn = screen.getByTitle(/Salvar keyword/i)
    fireEvent.click(starBtn)
    await waitFor(() => {
      expect(mockToggleKeywordFavorite).toHaveBeenCalledWith('launch-1', 'to favor', 55, undefined, 2, null)
    })
  })
})
