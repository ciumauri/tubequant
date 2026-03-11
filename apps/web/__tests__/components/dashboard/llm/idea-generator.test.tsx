import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { IdeaGenerator } from '@/components/dashboard/llm/idea-generator'
import * as starterApi from '@/lib/api/starter'

jest.mock('@/lib/api/starter')
const mockGenerateVideoIdeas = starterApi.generateVideoIdeas as jest.MockedFunction<typeof starterApi.generateVideoIdeas>
const mockGetNiches = starterApi.getNiches as jest.MockedFunction<typeof starterApi.getNiches>
const mockGetSubnichesByNicheId = starterApi.getSubnichesByNicheId as jest.MockedFunction<typeof starterApi.getSubnichesByNicheId>

const mockConfigs = [
  {
    id: 'cfg1',
    provider: 'openai',
    display_name: 'OpenAI',
    model: 'gpt-4',
    available_models: ['gpt-4', 'gpt-3.5'],
  },
]

describe('IdeaGenerator', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetNiches.mockResolvedValue({ niches: [{ id: 1, name: 'Tech', score: 100 }], total: 1 })
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [{ id: 1, name: 'Dev', niche_id: 1, score: 50 }], total: 1 })
  })

  it('renders empty state when no configs', () => {
    render(<IdeaGenerator configs={[]} />)
    expect(screen.getByText('Nenhuma configuração LLM')).toBeInTheDocument()
    expect(screen.getByText(/Configure um provedor LLM para gerar ideias/)).toBeInTheDocument()
  })

  it('renders form when configs provided', async () => {
    render(<IdeaGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByText('Gerar Ideias Virais')).toBeInTheDocument()
    })
    expect(screen.getByText(/Escolha o nicho e o subnicho/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Gerar \d+ ideias?/i })).toBeInTheDocument()
  })

  it('shows validation error when generating without niche and subniche', async () => {
    mockGetNiches.mockResolvedValue({ niches: [], total: 0 })
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [], total: 0 })
    render(<IdeaGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar \d+ ideias?/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar \d+ ideias?/i }))
    await waitFor(() => {
      expect(screen.getByText(/Preencha niche, subniche e tipo de conteúdo/)).toBeInTheDocument()
    })
    expect(mockGenerateVideoIdeas).not.toHaveBeenCalled()
  })

  it('calls API and shows success when form is valid', async () => {
    mockGenerateVideoIdeas.mockResolvedValue({
      ideas: [
        {
          title: 'Idea 1',
          description: 'Desc',
          viral_potential: 8,
          estimated_views: '10k',
          difficulty: 'easy' as const,
        },
      ],
      metadata: { tokens_used: 100, niche: '', subniche: '', content_type: '', count_requested: 5, provider: '', model: '', cost_usd: '' },
    } as any)

    render(<IdeaGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar \d+ ideias?/i })).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(mockGetSubnichesByNicheId).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar \d+ ideias?/i }))

    await waitFor(() => {
      expect(mockGenerateVideoIdeas).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByText('Ideias geradas com sucesso!')).toBeInTheDocument()
    })
  })

  it('calls onIdeasGenerated when generation succeeds', async () => {
    const payload = {
      ideas: [
        { title: 'I1', description: 'D1', viral_potential: 7, estimated_views: '5k', difficulty: 'medium' as const },
      ],
      metadata: { tokens_used: 50, niche: '', subniche: '', content_type: '', count_requested: 5, provider: '', model: '', cost_usd: '' },
    }
    mockGenerateVideoIdeas.mockResolvedValue(payload as any)
    const onIdeasGenerated = jest.fn()

    render(<IdeaGenerator configs={mockConfigs} onIdeasGenerated={onIdeasGenerated} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar \d+ ideias?/i })).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(mockGetSubnichesByNicheId).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar \d+ ideias?/i }))

    await waitFor(() => {
      expect(onIdeasGenerated).toHaveBeenCalledWith(payload)
    })
  })

  it('shows error message when API rejects', async () => {
    mockGenerateVideoIdeas.mockRejectedValue(new Error('API error'))
    render(<IdeaGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar \d+ ideias?/i })).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(mockGetSubnichesByNicheId).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar \d+ ideias?/i }))
    await waitFor(() => {
      expect(screen.getByText('API error')).toBeInTheDocument()
    })
  })

  it('shows "no ideas returned" when API returns empty ideas', async () => {
    mockGenerateVideoIdeas.mockResolvedValue({
      ideas: [],
      metadata: { tokens_used: 0, niche: '', subniche: '', content_type: '', count_requested: 5, provider: '', model: '', cost_usd: '' },
    } as any)
    render(<IdeaGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar \d+ ideias?/i })).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(mockGetSubnichesByNicheId).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar \d+ ideias?/i }))
    await waitFor(() => {
      expect(screen.getByText(/Nenhuma ideia retornada/)).toBeInTheDocument()
    })
  })

  it('renders difficulty labels (Fácil, Médio, Difícil) for ideas', async () => {
    mockGenerateVideoIdeas.mockResolvedValue({
      ideas: [
        { title: 'Easy idea', description: '', viral_potential: 9, estimated_views: '100k', difficulty: 'easy' as const },
        { title: 'Hard idea', description: '', viral_potential: 3, estimated_views: '1k', difficulty: 'hard' as const },
        { title: 'Medium idea', description: '', viral_potential: 5, estimated_views: '10k', difficulty: 'medium' as const },
      ],
      metadata: { tokens_used: 100, niche: '', subniche: '', content_type: '', count_requested: 5, provider: '', model: '', cost_usd: '' },
    } as any)
    render(<IdeaGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar \d+ ideias?/i })).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(mockGetSubnichesByNicheId).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar \d+ ideias?/i }))
    await waitFor(() => {
      expect(screen.getByText('Fácil')).toBeInTheDocument()
      expect(screen.getByText('Difícil')).toBeInTheDocument()
      expect(screen.getByText('Médio')).toBeInTheDocument()
    })
  })
})
