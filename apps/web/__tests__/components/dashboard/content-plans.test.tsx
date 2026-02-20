import React from 'react'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { ContentPlans } from '@/components/dashboard/content-plans'
import * as starterApi from '@/lib/api/starter'

jest.mock('@/lib/api/starter')
const mockRouterPush = jest.fn()
jest.mock('next/navigation', () => ({ useRouter: () => ({ push: mockRouterPush, replace: jest.fn() }) }))
jest.mock('@/lib/utils/toast', () => ({ toast: { success: jest.fn(), error: jest.fn() } }))
jest.mock('@/components/dashboard/llm/llm-content-panel', () => ({ LLMContentPanel: () => <div data-testid="llm-panel" /> }))

const mockGetContentPlans = starterApi.getContentPlans as jest.MockedFunction<typeof starterApi.getContentPlans>
const mockGetContentPlanProgress = starterApi.getContentPlanProgress as jest.MockedFunction<typeof starterApi.getContentPlanProgress>
const mockGenerateContentPlan = starterApi.generateContentPlan as jest.MockedFunction<typeof starterApi.generateContentPlan>
const mockDeleteContentPlan = starterApi.deleteContentPlan as jest.MockedFunction<typeof starterApi.deleteContentPlan>
const mockUpdateContentPlanProgress = starterApi.updateContentPlanProgress as jest.MockedFunction<typeof starterApi.updateContentPlanProgress>
const mockGenerateDayVariation = starterApi.generateDayVariation as jest.MockedFunction<typeof starterApi.generateDayVariation>

describe('ContentPlans', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockRouterPush.mockClear()
    mockGetContentPlans.mockResolvedValue({ plans: [], total: 0 })
    mockGetContentPlanProgress.mockResolvedValue({ progress: [], completion_rate: 0 })
    mockGenerateContentPlan.mockResolvedValue({ plan: {} as any, estimated_videos: 7, difficulty_level: 'easy', success_probability: 0.8 })
    mockDeleteContentPlan.mockResolvedValue(undefined)
    mockUpdateContentPlanProgress.mockResolvedValue({ progress: {} as any, completion_rate: 50 })
    mockGenerateDayVariation.mockResolvedValue({ dayNumber: 1, newTitle: 'T', newHook: 'H', newScript: [], newCta: 'C' })
  })

  it('shows loading then content area', async () => {
    mockGetContentPlans.mockImplementation(() => new Promise((r) => setTimeout(() => r({ plans: [], total: 0 }), 10)))
    render(<ContentPlans />)
    await waitFor(() => {
      expect(mockGetContentPlans).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.queryByText(/Carregando/)).not.toBeInTheDocument()
    })
  })

  it('renders after plans loaded', async () => {
    render(<ContentPlans />)
    await waitFor(() => {
      expect(mockGetContentPlans).toHaveBeenCalled()
    })
    expect(screen.getByTestId('llm-panel') ?? document.body).toBeTruthy()
  })

  it('shows empty state when no plans', async () => {
    render(<ContentPlans />)
    await waitFor(() => {
      expect(mockGetContentPlans).toHaveBeenCalled()
    })
    expect(screen.getByText('Planos de Conteúdo')).toBeInTheDocument()
    expect(screen.getByText(/Você ainda não escolheu seu nicho/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Novo Plano/i })).toBeInTheDocument()
  })

  it('shows plans list and quick create when plans exist', async () => {
    const mockPlan = {
      id: 'plan-1',
      user_id: 'u1',
      niche_id: 1,
      period_days: 7,
      plan_json: JSON.stringify({ niche: 'Tech', subniche: 'Dev' }),
      created_at: '2024-01-01T00:00:00Z',
    }
    mockGetContentPlans.mockResolvedValue({ plans: [mockPlan], total: 1 })
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByText('Planos de Conteúdo')).toBeInTheDocument()
    })
    expect(screen.getByText('Plano: Tech')).toBeInTheDocument()
    expect(screen.getByText(/7 dias · Dev/)).toBeInTheDocument()
    const novoPlanoBtn = screen.getByRole('button', { name: /Novo Plano/i })
    fireEvent.click(novoPlanoBtn)
    await waitFor(() => {
      expect(screen.getByText('Novo plano rápido')).toBeInTheDocument()
    })
    expect(screen.getByText(/Quantos dias?/)).toBeInTheDocument()
    expect(screen.getByText(/Gerar meu plano de/)).toBeInTheDocument()
  })

  it('opens quick create and shows period options', async () => {
    mockGetContentPlans.mockResolvedValue({
      plans: [{ id: 'p1', user_id: 'u1', niche_id: 1, period_days: 7, plan_json: '{}', created_at: '2024-01-01T00:00:00Z' }],
      total: 1,
    })
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Novo Plano/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Novo Plano/i }))
    await waitFor(() => {
      expect(screen.getByText(/Quantos dias\?/)).toBeInTheDocument()
    })
    expect(screen.getAllByRole('button', { name: /7\s*dias/i }).length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByRole('button', { name: /30\s*dias/i }).length).toBeGreaterThanOrEqual(1)
  })

  it('selects plan and loads progress', async () => {
    const mockPlan = {
      id: 'plan-1',
      user_id: 'u1',
      niche_id: 1,
      period_days: 7,
      plan_json: JSON.stringify({ niche: 'Tech', subniche: 'Dev', days: [{ day: 1, title: 'Day 1' }] }),
      created_at: '2024-01-01T00:00:00Z',
    }
    mockGetContentPlans.mockResolvedValue({ plans: [mockPlan], total: 1 })
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByText('Plano: Tech')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByText('Plano: Tech'))
    await waitFor(() => {
      expect(mockGetContentPlanProgress).toHaveBeenCalledWith('plan-1')
    })
    await waitFor(() => {
      expect(screen.getByText(/Dia 1/)).toBeInTheDocument()
    })
  })

  it('quick create calls generateContentPlan and reloads plans', async () => {
    const mockPlan = {
      id: 'p1',
      user_id: 'u1',
      niche_id: 1,
      period_days: 7,
      plan_json: '{}',
      created_at: '2024-01-01T00:00:00Z',
    }
    mockGetContentPlans.mockResolvedValue({ plans: [mockPlan], total: 1 })
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Novo Plano/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Novo Plano/i }))
    await waitFor(() => {
      expect(screen.getByText(/Gerar meu plano de/)).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar meu plano de 7 dias/i }))
    await waitFor(() => {
      expect(mockGenerateContentPlan).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(mockGetContentPlans).toHaveBeenCalledTimes(2)
    })
  })

  it('opens delete dialog and cancel closes it', async () => {
    const mockPlan = {
      id: 'plan-1',
      user_id: 'u1',
      niche_id: 1,
      period_days: 7,
      plan_json: JSON.stringify({ niche: 'Tech' }),
      created_at: '2024-01-01T00:00:00Z',
    }
    mockGetContentPlans.mockResolvedValue({ plans: [mockPlan], total: 1 })
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByText('Plano: Tech')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByText('Plano: Tech'))
    await waitFor(() => {
      expect(mockGetContentPlanProgress).toHaveBeenCalled()
    })
    const deleteBtn = screen.getByTitle('Excluir plano')
    fireEvent.click(deleteBtn)
    await waitFor(() => {
      expect(screen.getByText('Excluir Plano')).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: /Cancelar/i })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Cancelar/i }))
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: /Cancelar/i })).not.toBeInTheDocument()
    })
    expect(mockDeleteContentPlan).not.toHaveBeenCalled()
  })

  it('shows error when load plans fails', async () => {
    const toast = require('@/lib/utils/toast').toast
    mockGetContentPlans.mockRejectedValue(new Error('Network error'))
    render(<ContentPlans />)
    await waitFor(() => {
      expect(mockGetContentPlans).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Erro ao carregar planos', expect.any(Object))
    })
  })

  it('confirm delete calls deleteContentPlan and reloads', async () => {
    const mockPlan = {
      id: 'plan-1',
      user_id: 'u1',
      niche_id: 1,
      period_days: 7,
      plan_json: JSON.stringify({ niche: 'Tech' }),
      created_at: '2024-01-01T00:00:00Z',
    }
    mockGetContentPlans.mockResolvedValue({ plans: [mockPlan], total: 1 })
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByText('Plano: Tech')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByText('Plano: Tech'))
    await waitFor(() => {
      expect(mockGetContentPlanProgress).toHaveBeenCalled()
    })
    fireEvent.click(screen.getByTitle('Excluir plano'))
    await waitFor(() => {
      expect(screen.getByText('Excluir Plano')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /^Excluir$/i }))
    await waitFor(() => {
      expect(mockDeleteContentPlan).toHaveBeenCalledWith('plan-1')
    })
    await waitFor(() => {
      expect(mockGetContentPlans).toHaveBeenCalledTimes(2)
    })
  })

  it('mark as done calls updateContentPlanProgress', async () => {
    const mockPlan = {
      id: 'plan-1',
      user_id: 'u1',
      niche_id: 1,
      period_days: 7,
      plan_json: JSON.stringify({ niche: 'Tech', subniche: 'Dev', days: [{ day: 1, title: 'Day 1', hook: 'H', script: 'S', cta: 'C' }] }),
      created_at: '2024-01-01T00:00:00Z',
    }
    mockGetContentPlans.mockResolvedValue({ plans: [mockPlan], total: 1 })
    mockGetContentPlanProgress.mockResolvedValue({
      progress: [{ id: 1, user_id: 'u1', plan_id: 'plan-1', step: 'day_1', status: 'pending', updated_at: '' }],
      completion_rate: 0,
    })
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByText('Plano: Tech')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByText('Plano: Tech'))
    await waitFor(() => {
      expect(screen.getByText(/Marcar como feito/i)).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Marcar como feito/i }))
    await waitFor(() => {
      expect(mockUpdateContentPlanProgress).toHaveBeenCalledWith('plan-1', { step: 'day_1', status: 'completed' })
    })
  })

  it('shows error when load progress fails', async () => {
    const toast = require('@/lib/utils/toast').toast
    const mockPlan = {
      id: 'plan-1',
      user_id: 'u1',
      niche_id: 1,
      period_days: 7,
      plan_json: JSON.stringify({ niche: 'Tech' }),
      created_at: '2024-01-01T00:00:00Z',
    }
    mockGetContentPlans.mockResolvedValue({ plans: [mockPlan], total: 1 })
    mockGetContentPlanProgress.mockRejectedValue(new Error('Progress error'))
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByText('Plano: Tech')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByText('Plano: Tech'))
    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Erro ao carregar progresso', expect.any(Object))
    })
  })

  it('shows error when quick create fails', async () => {
    const toast = require('@/lib/utils/toast').toast
    mockGetContentPlans.mockResolvedValue({
      plans: [{ id: 'p1', user_id: 'u1', niche_id: 1, period_days: 7, plan_json: '{}', created_at: '2024-01-01T00:00:00Z' }],
      total: 1,
    })
    mockGenerateContentPlan.mockRejectedValue(new Error('Generate failed'))
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Novo Plano/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Novo Plano/i }))
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Gerar meu plano de 7 dias/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Gerar meu plano de 7 dias/i }))
    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Erro ao gerar plano', expect.any(Object))
    })
  })

  it('navigates to starter wizard when clicking Ir para Starter AI', async () => {
    mockGetContentPlans.mockResolvedValue({ plans: [], total: 0 })
    render(<ContentPlans />)
    await waitFor(() => {
      expect(screen.getByText(/Ir para Starter AI/i)).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Ir para Starter AI/i }))
    expect(mockRouterPush).toHaveBeenCalledWith('/dashboard/starter-wizard')
  })
})
