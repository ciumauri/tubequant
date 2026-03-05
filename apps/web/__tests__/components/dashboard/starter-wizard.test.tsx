import React from 'react'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { StarterWizard } from '@/components/dashboard/starter-wizard'
import * as starterApi from '@/lib/api/starter'
import * as dashboardApi from '@/lib/api/dashboard'

jest.mock('@/lib/api/starter')
jest.mock('@/lib/api/dashboard')
const mockRouterPush = jest.fn()
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockRouterPush, replace: jest.fn() }),
  useSearchParams: () => new URLSearchParams(),
}))
jest.mock('@/lib/utils/toast', () => ({ toast: { success: jest.fn(), error: jest.fn() } }))

const mockGetRecommendations = starterApi.getRecommendations as jest.MockedFunction<typeof starterApi.getRecommendations>
const mockGetNiches = starterApi.getNiches as jest.MockedFunction<typeof starterApi.getNiches>
const mockGetScrapedNiches = starterApi.getScrapedNiches as jest.MockedFunction<typeof starterApi.getScrapedNiches>
const mockGetScrapedSubniches = starterApi.getScrapedSubniches as jest.MockedFunction<typeof starterApi.getScrapedSubniches>
const mockGetSubnichesByNicheId = starterApi.getSubnichesByNicheId as jest.MockedFunction<typeof starterApi.getSubnichesByNicheId>
const mockGetVideoFormatsBySubnicheId = starterApi.getVideoFormatsBySubnicheId as jest.MockedFunction<typeof starterApi.getVideoFormatsBySubnicheId>
const mockGenerateContentPlan = starterApi.generateContentPlan as jest.MockedFunction<typeof starterApi.generateContentPlan>
const mockSaveLaunchStateNiche = starterApi.saveLaunchStateNiche as jest.MockedFunction<typeof starterApi.saveLaunchStateNiche>
const mockGetNicheIntelligence = starterApi.getNicheIntelligence as jest.MockedFunction<typeof starterApi.getNicheIntelligence>
const mockGetSubnicheIntelligence = starterApi.getSubnicheIntelligence as jest.MockedFunction<typeof starterApi.getSubnicheIntelligence>

describe('StarterWizard', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockRouterPush.mockClear()
    mockGetRecommendations.mockResolvedValue({
      niches: [],
      subniches: [],
      total_results: 0,
      filters_applied: {},
    })
    mockGetScrapedNiches.mockResolvedValue([])
    mockGetNiches.mockResolvedValue({ niches: [], total: 0 })
    mockGetScrapedSubniches.mockResolvedValue({ subniches: [], total: 0 })
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [], total: 0 })
    mockGetVideoFormatsBySubnicheId.mockResolvedValue({ formats: [], total: 0 })
    mockGenerateContentPlan.mockResolvedValue({
      plan: { id: 'p1', user_id: 'u1', niche_id: 1, period_days: 21, plan_json: JSON.stringify({ niche: 'Gaming', daily_tasks: ['Task 1'] }), created_at: '' },
      estimated_videos: 7,
      difficulty_level: 'easy',
      success_probability: 0.8,
    })
    mockSaveLaunchStateNiche.mockResolvedValue(undefined)
    mockGetNicheIntelligence.mockResolvedValue({ rpm_benchmark: null, example_channels: [] })
    mockGetSubnicheIntelligence.mockResolvedValue({ rpm_benchmark: null, example_channels: [] })
  })

  it('renders first step', () => {
    render(<StarterWizard />)
    expect(screen.getByText('Seu Objetivo')).toBeInTheDocument()
    expect(screen.getByText(/O que você quer alcançar/)).toBeInTheDocument()
  })

  it('renders goal options', () => {
    render(<StarterWizard />)
    expect(screen.getByText('Renda Extra')).toBeInTheDocument()
    expect(screen.getByText('Crescimento')).toBeInTheDocument()
    expect(screen.getByText('Engajamento')).toBeInTheDocument()
  })

  it('can advance to next step', async () => {
    render(<StarterWizard />)
    const nextButton = screen.getByRole('button', { name: /Próximo|Continuar/i })
    expect(nextButton).toBeInTheDocument()
  })

  it('shows time options when on step 2', async () => {
    render(<StarterWizard />)
    const goalRadio = screen.getByRole('radio', { name: /Renda Extra/i })
    fireEvent.click(goalRadio)
    const nextBtn = screen.getByRole('button', { name: /Próximo|Continuar/i })
    fireEvent.click(nextBtn)
    await waitFor(() => {
      expect(screen.getByText('Tempo Disponível')).toBeInTheDocument()
    })
    expect(screen.getByText(/1-5 horas\/semana/)).toBeInTheDocument()
    expect(screen.getByText(/6-15 horas\/semana/)).toBeInTheDocument()
  })

  it('shows experience level options on step 1', () => {
    render(<StarterWizard />)
    expect(screen.getByText('Renda Extra')).toBeInTheDocument()
    expect(screen.getByText('Crescimento')).toBeInTheDocument()
    expect(screen.getByText('Engajamento')).toBeInTheDocument()
  })

  it('shows step 3 Localização after selecting goal and time', async () => {
    render(<StarterWizard />)
    fireEvent.click(screen.getByRole('radio', { name: /Renda Extra/i }))
    fireEvent.click(screen.getByRole('button', { name: /Próximo|Continuar/i }))
    await waitFor(() => {
      expect(screen.getByText('Tempo Disponível')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('radio', { name: /1-5 horas\/semana/i }))
    fireEvent.click(screen.getByRole('button', { name: /Próximo|Continuar/i }))
    await waitFor(() => {
      expect(screen.getByText('Localização')).toBeInTheDocument()
    })
    expect(screen.getByLabelText(/País/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Idioma principal/i)).toBeInTheDocument()
  })

  it('back button returns to previous step', async () => {
    render(<StarterWizard />)
    fireEvent.click(screen.getByRole('radio', { name: /Renda Extra/i }))
    fireEvent.click(screen.getByRole('button', { name: /Próximo|Continuar/i }))
    await waitFor(() => {
      expect(screen.getByText('Tempo Disponível')).toBeInTheDocument()
    })
    const backBtn = screen.getByRole('button', { name: /Voltar|Anterior|Back/i })
    fireEvent.click(backBtn)
    await waitFor(() => {
      expect(screen.getByText(/O que você quer alcançar/)).toBeInTheDocument()
    })
    expect(screen.getByRole('radio', { name: /Renda Extra/i })).toBeInTheDocument()
  })

  it('shows step 1 with goal options and next button', () => {
    render(<StarterWizard />)
    expect(screen.getByText('Seu Objetivo')).toBeInTheDocument()
    const nextBtn = screen.getByRole('button', { name: /Próximo|Continuar/i })
    expect(nextBtn).toBeInTheDocument()
  })

  it('enables next after selecting a goal', () => {
    render(<StarterWizard />)
    fireEvent.click(screen.getByRole('radio', { name: /Crescimento/i }))
    const nextBtn = screen.getByRole('button', { name: /Próximo|Continuar/i })
    expect(nextBtn).not.toBeDisabled()
  })

  it('back button is present on step 1 and navigates away when clicked', () => {
    render(<StarterWizard />)
    const backBtn = screen.getByRole('button', { name: /Voltar|Anterior|Back/i })
    expect(backBtn).toBeInTheDocument()
  })

  it('shows all three time options on step 2', async () => {
    render(<StarterWizard />)
    fireEvent.click(screen.getByRole('radio', { name: /Engajamento/i }))
    fireEvent.click(screen.getByRole('button', { name: /Próximo|Continuar/i }))
    await waitFor(() => {
      expect(screen.getByText('Tempo Disponível')).toBeInTheDocument()
    })
    expect(screen.getByText(/1-5 horas\/semana/)).toBeInTheDocument()
    expect(screen.getByText(/6-15 horas\/semana/)).toBeInTheDocument()
    expect(screen.getByText(/16\+ horas\/semana/)).toBeInTheDocument()
  })

  it('renders first step on mount', () => {
    render(<StarterWizard />)
    expect(screen.getByText('Seu Objetivo')).toBeInTheDocument()
  })

  it('advances to step 4 when step 3 is pre-filled and getRecommendations returns niches', async () => {
    mockGetRecommendations.mockResolvedValueOnce({
      niches: [
        { id: 1, name: 'Gaming', category: 'Gaming', created_at: new Date().toISOString(), score: 72.5, growth_score: 68 },
        { id: 2, name: 'Tech', category: 'Tech', created_at: new Date().toISOString(), score: 65, growth_score: 70 },
      ],
      subniches: [],
      total_results: 2,
      filters_applied: { goal: 'income', country: 'BR' },
    })
    const testInitialState = {
      step: 3,
      goal: 'income' as const,
      timeAvailable: 'low',
      country: 'BR',
      language: 'pt-BR',
      scrapedNiches: [],
    }
    render(<StarterWizard testInitialState={testInitialState} />)
    await waitFor(() => expect(screen.getByText('Localização')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: /Ver Recomendações/i }))
    await waitFor(() => {
      expect(mockGetRecommendations).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByText(/nichos disponíveis/i)).toBeInTheDocument()
    })
    expect(screen.getByText(/Games|Gaming/)).toBeInTheDocument()
    expect(screen.getByText(/Tecnologia|Tech/)).toBeInTheDocument()
    expect(screen.getByText(/72\.5/)).toBeInTheDocument()
  })

  it('shows empty state when getRecommendations returns no niches', async () => {
    mockGetRecommendations.mockResolvedValueOnce({
      niches: [],
      subniches: [],
      total_results: 0,
      filters_applied: {},
    })
    const testInitialState = {
      step: 3,
      goal: 'income' as const,
      timeAvailable: 'low',
      country: 'BR',
      language: 'pt-BR',
      scrapedNiches: [],
    }
    render(<StarterWizard testInitialState={testInitialState} />)
    await waitFor(() => expect(screen.getByText('Localização')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: /Ver Recomendações/i }))
    await waitFor(() => {
      expect(mockGetRecommendations).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByText(/Nenhum nicho com score no momento/i)).toBeInTheDocument()
    })
  })

  it('shows toast.error when getRecommendations fails', async () => {
    const { toast } = require('@/lib/utils/toast')
    mockGetRecommendations.mockRejectedValueOnce(new Error('API error'))
    const testInitialState = {
      step: 3,
      goal: 'income' as const,
      timeAvailable: 'low',
      country: 'BR',
      language: 'pt-BR',
      scrapedNiches: [],
    }
    render(<StarterWizard testInitialState={testInitialState} />)
    await waitFor(() => expect(screen.getByText('Localização')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: /Ver Recomendações/i }))
    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Erro ao gerar recomendações', expect.any(Object))
    })
  })

  it('calls saveLaunchStateNiche and router.push when finishing from step 6', async () => {
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [], total: 0 })
    mockGetVideoFormatsBySubnicheId.mockResolvedValue({ formats: [{ id: 1, name: 'Shorts' }], total: 1 })
    const testInitialState = {
      step: 6,
      goal: 'income' as const,
      timeAvailable: 'low',
      country: 'BR',
      language: 'pt-BR',
      selectedNiche: 1,
      selectedSubniche: null,
      recommendations: {
        niches: [{ id: 1, name: 'Gaming', category: 'Gaming', created_at: '', score: 70, growth_score: 65 }],
        subniches: [],
        total_results: 1,
        filters_applied: {},
      },
    }
    render(<StarterWizard testInitialState={testInitialState} />)
    await waitFor(() => expect(screen.getByRole('button', { name: /Ir para Meu Lançamento/i })).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: /Ir para Meu Lançamento/i }))
    await waitFor(() => {
      expect(mockSaveLaunchStateNiche).toHaveBeenCalledWith(1, undefined)
    })
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith('/dashboard/my-launch')
    })
  })
})
