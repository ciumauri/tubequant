import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { ScriptGenerator } from '@/components/dashboard/llm/script-generator'
import * as starterApi from '@/lib/api/starter'

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
}))
jest.mock('@/lib/api/starter')
const mockGenerateVideoScript = starterApi.generateVideoScript as jest.MockedFunction<typeof starterApi.generateVideoScript>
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

describe('ScriptGenerator', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockGetNiches.mockResolvedValue({ niches: [{ id: 1, name: 'Tech', score: 100 }], total: 1 })
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [{ id: 1, name: 'Dev', niche_id: 1, score: 50 }], total: 1 })
  })

  it('renders empty state when no configs', () => {
    render(<ScriptGenerator configs={[]} />)
    expect(screen.getByText('Nenhuma configuração LLM')).toBeInTheDocument()
    expect(screen.getByText(/Configure um provedor LLM para gerar scripts/)).toBeInTheDocument()
  })

  it('renders form when configs provided', () => {
    render(<ScriptGenerator configs={mockConfigs} />)
    expect(screen.getByText('Gerar Script de Vídeo')).toBeInTheDocument()
    expect(screen.getByText(/Crie um script detalhado para seu vídeo/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Gerar Script/i })).toBeInTheDocument()
  })

  it('shows validation error when generating without niche and subniche', async () => {
    mockGetNiches.mockResolvedValue({ niches: [], total: 0 })
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [], total: 0 })
    render(<ScriptGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar Script/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar Script/i }))
    await waitFor(() => {
      expect(screen.getByText(/Preencha niche e subniche/)).toBeInTheDocument()
    })
    expect(mockGenerateVideoScript).not.toHaveBeenCalled()
  })

  it('calls API and shows success when form is valid', async () => {
    mockGenerateVideoScript.mockResolvedValue({
      script: 'Intro...',
      metadata: {
        tokens_used: 200,
        niche: '',
        subniche: '',
        duration_minutes: 10,
        style: '',
        provider: '',
        model: '',
        cost_usd: '',
      },
    } as any)

    render(<ScriptGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar Script/i })).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(mockGetSubnichesByNicheId).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar Script/i }))

    await waitFor(() => {
      expect(mockGenerateVideoScript).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByText('Script gerado com sucesso!')).toBeInTheDocument()
    })
  })

  it('calls onScriptGenerated when generation succeeds', async () => {
    const payload = {
      script: 'Full script...',
      metadata: { tokens_used: 150, niche: '', subniche: '', duration_minutes: 12, style: '', provider: '', model: '', cost_usd: '' },
    }
    mockGenerateVideoScript.mockResolvedValue(payload as any)
    const onScriptGenerated = jest.fn()

    render(<ScriptGenerator configs={mockConfigs} onScriptGenerated={onScriptGenerated} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar Script/i })).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(mockGetSubnichesByNicheId).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar Script/i }))

    await waitFor(() => {
      expect(onScriptGenerated).toHaveBeenCalledWith(payload)
    })
  })

  it('shows error message when API rejects', async () => {
    mockGenerateVideoScript.mockRejectedValue(new Error('Script API failed'))
    render(<ScriptGenerator configs={mockConfigs} />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar Script/i })).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(mockGetSubnichesByNicheId).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar Script/i }))
    await waitFor(() => {
      expect(screen.getByText('Script API failed')).toBeInTheDocument()
    })
  })
})
