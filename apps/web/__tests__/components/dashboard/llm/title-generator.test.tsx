import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { TitleGenerator } from '@/components/dashboard/llm/title-generator'
import * as starterApi from '@/lib/api/starter'

jest.mock('@/lib/api/starter')
const mockGenerateVideoTitles = starterApi.generateVideoTitles as jest.MockedFunction<typeof starterApi.generateVideoTitles>
const mockGetNiches = starterApi.getNiches as jest.MockedFunction<typeof starterApi.getNiches>
const mockGetSubnichesByNicheId = starterApi.getSubnichesByNicheId as jest.MockedFunction<typeof starterApi.getSubnichesByNicheId>

const mockConfigs = [
  {
    id: 'cfg1',
    provider: 'openai',
    display_name: 'OpenAI',
    model: 'gpt-4',
    available_models: ['gpt-4'],
  },
]

describe('TitleGenerator', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetNiches.mockResolvedValue({ niches: [{ id: 1, name: 'Tech', score: 100 }], total: 1 })
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [{ id: 1, name: 'Dev', niche_id: 1, score: 50 }], total: 1 })
  })

  it('renders empty state when no configs', () => {
    render(<TitleGenerator configs={[]} />)
    expect(screen.getByText('Nenhuma configuração LLM')).toBeInTheDocument()
    expect(screen.getByText(/Configure um provedor LLM para gerar títulos/)).toBeInTheDocument()
  })

  it('renders form when configs provided', () => {
    render(<TitleGenerator configs={mockConfigs} />)
    expect(screen.getByText('Gerar Títulos Otimizados')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Ex: Como aprender programação do zero')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Gerar Títulos/i })).toBeInTheDocument()
  })

  it('shows validation error when generating without topic and niche', async () => {
    mockGetNiches.mockResolvedValue({ niches: [], total: 0 })
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [], total: 0 })
    render(<TitleGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar Títulos/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar Títulos/i }))
    await waitFor(() => {
      expect(screen.getByText(/Preencha tópico e niche/)).toBeInTheDocument()
    })
    expect(mockGenerateVideoTitles).not.toHaveBeenCalled()
  })

  it('calls API and shows success when form is valid', async () => {
    mockGenerateVideoTitles.mockResolvedValue({
      titles: ['Title 1', 'Title 2'],
      metadata: { tokens_used: 80, topic: '', niche: '', count_requested: 5, provider: '', model: '', cost_usd: '' },
    } as any)

    render(<TitleGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar Títulos/i })).toBeInTheDocument()
    })
    const topicInput = screen.getByPlaceholderText('Ex: Como aprender programação do zero')
    fireEvent.change(topicInput, { target: { value: 'Aprender React' } })
    fireEvent.click(screen.getByRole('button', { name: /Gerar Títulos/i }))

    await waitFor(() => {
      expect(mockGenerateVideoTitles).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByText('Títulos gerados com sucesso!')).toBeInTheDocument()
    })
  })

  it('calls onTitlesGenerated when generation succeeds', async () => {
    const payload = {
      titles: ['T1', 'T2'],
      metadata: { tokens_used: 60, topic: '', niche: '', count_requested: 5, provider: '', model: '', cost_usd: '' },
    }
    mockGenerateVideoTitles.mockResolvedValue(payload as any)
    const onTitlesGenerated = jest.fn()

    render(<TitleGenerator configs={mockConfigs} onTitlesGenerated={onTitlesGenerated} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar Títulos/i })).toBeInTheDocument()
    })
    fireEvent.change(screen.getByPlaceholderText('Ex: Como aprender programação do zero'), {
      target: { value: 'Tópico' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar Títulos/i }))

    await waitFor(() => {
      expect(onTitlesGenerated).toHaveBeenCalledWith(payload)
    })
  })
})
