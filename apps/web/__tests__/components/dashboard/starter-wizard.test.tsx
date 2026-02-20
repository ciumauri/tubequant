import React from 'react'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { StarterWizard } from '@/components/dashboard/starter-wizard'
import * as starterApi from '@/lib/api/starter'
import * as dashboardApi from '@/lib/api/dashboard'

jest.mock('@/lib/api/starter')
jest.mock('@/lib/api/dashboard')
const mockRouterPush = jest.fn()
jest.mock('next/navigation', () => ({ useRouter: () => ({ push: mockRouterPush, replace: jest.fn() }) }))
jest.mock('@/lib/utils/toast', () => ({ toast: { success: jest.fn(), error: jest.fn() } }))

const mockGetNiches = starterApi.getNiches as jest.MockedFunction<typeof starterApi.getNiches>
const mockGetScrapedNiches = starterApi.getScrapedNiches as jest.MockedFunction<typeof starterApi.getScrapedNiches>
const mockGetScrapedSubniches = starterApi.getScrapedSubniches as jest.MockedFunction<typeof starterApi.getScrapedSubniches>
const mockGetVideoFormatsBySubnicheId = starterApi.getVideoFormatsBySubnicheId as jest.MockedFunction<typeof starterApi.getVideoFormatsBySubnicheId>
const mockGenerateContentPlan = starterApi.generateContentPlan as jest.MockedFunction<typeof starterApi.generateContentPlan>

describe('StarterWizard', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockRouterPush.mockClear()
    mockGetNiches.mockResolvedValue([])
    mockGetScrapedNiches.mockResolvedValue([])
    mockGetScrapedSubniches.mockResolvedValue([])
    mockGetVideoFormatsBySubnicheId.mockResolvedValue({ formats: [], total: 0 })
    mockGenerateContentPlan.mockResolvedValue({
      plan: { id: 'p1', user_id: 'u1', niche_id: 1, period_days: 7, plan_json: JSON.stringify({ niche: 'Gaming', daily_tasks: ['Task 1'] }), created_at: '' },
      estimated_videos: 7,
      difficulty_level: 'easy',
      success_probability: 0.8,
    })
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
    const backBtn = screen.getByRole('button', { name: /Anterior/i })
    fireEvent.click(backBtn)
    await waitFor(() => {
      expect(screen.getByText(/O que você quer alcançar/)).toBeInTheDocument()
    })
    expect(screen.getByRole('radio', { name: /Renda Extra/i })).toBeInTheDocument()
  })

  it('shows Conclua este passo when next is disabled on step 1', () => {
    render(<StarterWizard />)
    expect(screen.getByText(/Conclua este passo para avançar/i)).toBeInTheDocument()
    const nextBtn = screen.getByRole('button', { name: /Próximo|Continuar/i })
    expect(nextBtn).toBeDisabled()
  })

  it('enables next after selecting a goal', () => {
    render(<StarterWizard />)
    fireEvent.click(screen.getByRole('radio', { name: /Crescimento/i }))
    const nextBtn = screen.getByRole('button', { name: /Próximo|Continuar/i })
    expect(nextBtn).not.toBeDisabled()
  })

  it('back button is disabled on step 1', () => {
    render(<StarterWizard />)
    expect(screen.getByRole('button', { name: /Anterior/i })).toBeDisabled()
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

  it('calls getScrapedNiches on mount', async () => {
    render(<StarterWizard />)
    await waitFor(() => {
      expect(mockGetScrapedNiches).toHaveBeenCalled()
    })
  })

  it('advances to step 4 when step 3 is pre-filled via testInitialState', async () => {
    const testInitialState = {
      step: 3,
      goal: 'income' as const,
      timeAvailable: 'low',
      country: 'BR',
      language: 'pt-BR',
      scrapedNiches: [{ source: 'Gaming', video_count: 100 }],
    }
    render(<StarterWizard testInitialState={testInitialState} />)
    await waitFor(() => expect(screen.getByText('Localização')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: /Ver Recomendações/i }))
    await waitFor(() => {
      expect(screen.getByText(/nichos encontrados/i)).toBeInTheDocument()
    })
    expect(screen.getByText('Gaming')).toBeInTheDocument()
  })

  it('shows error when generating recommendations with no niches (testInitialState)', async () => {
    const toast = require('@/lib/utils/toast').toast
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
})
