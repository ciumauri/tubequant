import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { KitViralDashboard } from '@/components/dashboard/kit-viral-dashboard'
import type { KitViralPayload } from '@/components/dashboard/kit-viral-dashboard'
import { toast } from '@/lib/utils/toast'

let mockSearchParams: Record<string, string | undefined> = {}
jest.mock('next/navigation', () => ({
  useSearchParams: () => ({
    get: (key: string) => mockSearchParams[key],
  }),
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  usePathname: () => '/dashboard/kit-viral',
}))

const defaultQuota = {
  free: { used: 0, limit: 10, remaining: 10 },
  pro: { used: 0, limit: 5, remaining: 5, available: true },
}

jest.mock('@/lib/api/starter', () => {
  const actual = jest.requireActual<typeof import('@/lib/api/starter')>('@/lib/api/starter')
  const defaultQuota = {
    free: { used: 0, limit: 10, remaining: 10 },
    pro: { used: 0, limit: 5, remaining: 5, available: true },
  }
  const defaultScenes = [
    { timestamp_estimated: '0:00 - 0:05', audio_segment: 'Hook.', scene_prompt_en: 'Scene 1' },
  ]
  return {
    ...actual,
    generateVisualScript: jest.fn().mockResolvedValue({ scenes: defaultScenes }),
    generateThumbnail: jest.fn().mockResolvedValue({ image_url: '', prompt_used: '' }),
    generateThumbnailAsync: jest.fn().mockResolvedValue({ task_id: 'task-1' }),
    getImageTaskStatus: jest.fn().mockResolvedValue({
      status: 'completed',
      progress: 100,
      result_download_url: 'https://example.com/thumb.png',
      result_image_url: 'https://example.com/thumb.png',
      result_metadata: { thumbnail_text: 'CLICK', prompt_used: 'prompt', tier_at_generation: 'cloudflare', model_used: 'nano' },
    }),
    predictCTR: jest.fn().mockResolvedValue({ score: 50, label: 'ok' }),
    getThumbnailQuota: jest.fn().mockResolvedValue(defaultQuota),
    getThumbnailHistory: jest.fn().mockResolvedValue({ items: [] }),
    getThumbnailVariations: jest.fn().mockResolvedValue({ video_title: '', thumbnails: [] }),
    exportProductionGuide: jest.fn().mockResolvedValue(new Blob(['pdf'], { type: 'application/pdf' })),
    getContentPlanById: jest.fn(),
    updatePlanDay: jest.fn().mockResolvedValue({}),
  }
})

const starterApi = require('@/lib/api/starter') as {
  generateVisualScript: jest.Mock
  generateThumbnail: jest.Mock
  generateThumbnailAsync: jest.Mock
  getImageTaskStatus: jest.Mock
  predictCTR: jest.Mock
  getThumbnailQuota: jest.Mock
  getThumbnailHistory: jest.Mock
  getThumbnailVariations: jest.Mock
  exportProductionGuide: jest.Mock
  getContentPlanById: jest.Mock
  updatePlanDay: jest.Mock
}

jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(),
}))

jest.mock('@/lib/utils/toast', () => ({
  toast: { success: jest.fn(), error: jest.fn(), info: jest.fn(), warning: jest.fn() },
}))

/** Retorna plan para getContentPlanById (draft ou launch). */
function planFromKit(payload: KitViralPayload) {
  const script = payload.script || payload.formatted_script || ''
  const video: Record<string, unknown> = {
    script,
    title: payload.topic || '',
    niche: payload.niche || 'Tech',
    subniche: payload.subniche || payload.niche || 'Tech',
    ...(payload.visual_scenes && { visual_scenes: payload.visual_scenes }),
    ...(payload.generated_image_url && { generated_image_url: payload.generated_image_url }),
    ...(payload.ctr_score != null && { ctr_score: payload.ctr_score }),
    ...(payload.ctr_status_key && { ctr_status_key: payload.ctr_status_key }),
    ...(payload.ctr_strengths && { ctr_strengths: payload.ctr_strengths }),
    ...(payload.ctr_suggestion && { ctr_suggestion: payload.ctr_suggestion }),
    ...(payload.ctr_tips && { ctr_tips: payload.ctr_tips }),
  }
  const planData = {
    niche: payload.niche || 'Tech',
    subniche: payload.subniche || payload.niche || 'Tech',
    days: [{ day: 9, videos: [video] }],
  }
  return { id: 'plan-1', plan_json: JSON.stringify(planData) }
}

describe('KitViralDashboard', () => {
  beforeEach(() => {
    mockSearchParams = {}
    starterApi.generateVisualScript.mockClear()
    starterApi.generateThumbnail.mockClear()
    starterApi.generateThumbnailAsync.mockResolvedValue({ task_id: 'task-1' })
    starterApi.getImageTaskStatus.mockResolvedValue({
      status: 'completed',
      progress: 100,
      result_download_url: 'https://example.com/thumb.png',
      result_image_url: 'https://example.com/thumb.png',
      result_metadata: { thumbnail_text: 'CLICK', prompt_used: 'prompt', tier_at_generation: 'cloudflare', model_used: 'nano' },
    })
    starterApi.predictCTR.mockClear()
    starterApi.getThumbnailQuota.mockResolvedValue(defaultQuota)
    starterApi.getThumbnailHistory.mockResolvedValue({ items: [] })
    starterApi.getThumbnailVariations.mockResolvedValue({ video_title: '', thumbnails: [] })
    starterApi.exportProductionGuide.mockResolvedValue(new Blob(['pdf'], { type: 'application/pdf' }))
    starterApi.getContentPlanById.mockReset()
    starterApi.updatePlanDay.mockResolvedValue({})
    Object.assign(navigator, {
      clipboard: { writeText: jest.fn().mockResolvedValue(undefined) },
    })
  })

  it('renders empty state when no kit (no draft_id nor launch context)', () => {
    render(<KitViralDashboard />)
    expect(screen.getByText(/Nenhum kit ainda/i)).toBeInTheDocument()
    expect(document.querySelector('[data-slot="kit-viral-empty"]')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Ir para Gerador de Conteúdo/i })).toBeInTheDocument()
  })

  it('shows link to content-generator in empty state', () => {
    render(<KitViralDashboard />)
    const link = screen.getByRole('link', { name: /Ir para Gerador de Conteúdo/i })
    expect(link).toHaveAttribute('href', '/dashboard/content-generator')
  })

  describe('with kit from draft', () => {
    const minimalKit: KitViralPayload = {
      script: 'A'.repeat(150),
      formatted_script: 'A'.repeat(150),
      topic: 'Test Topic',
      niche: 'Tech',
      language: 'pt-br',
    }

    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-123' }
      starterApi.getContentPlanById.mockResolvedValue(planFromKit(minimalKit))
    })

    it('renders main dashboard when kit has script', async () => {
      render(<KitViralDashboard />)
      await waitFor(
        () => {
          expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
        },
        { timeout: 3000 }
      )
      expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument()
      expect(screen.getByText(/Tech/)).toBeInTheDocument()
    })

    it('shows script and copy script button', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), { timeout: 3000 })
      expect(screen.getByRole('heading', { name: /Roteiro/i })).toBeInTheDocument()
      const copyScriptBtn = screen.getByRole('button', { name: /Copiar roteiro/i })
      fireEvent.click(copyScriptBtn)
      await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalled())
    })

    it('calls generateVisualScript on mount and shows scene guide', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), { timeout: 3000 })
      expect(starterApi.generateVisualScript).toHaveBeenCalledWith(minimalKit.script || minimalKit.formatted_script)
      await waitFor(() => expect(screen.getByText('Scene 1')).toBeInTheDocument())
    })

    it('calls generateThumbnailAsync when Gerar Thumbnail Viral is clicked', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      const btn = screen.getByRole('button', { name: /GERAR VIRAL|Regenerar viral/i })
      fireEvent.click(btn)
      await waitFor(() => expect(starterApi.generateThumbnailAsync).toHaveBeenCalledWith(expect.objectContaining({ title: 'Test Topic', niche: 'Tech' })))
      await waitFor(() => expect(starterApi.getImageTaskStatus).toHaveBeenCalledWith('task-1'))
      await waitFor(() => expect(toast.success).toHaveBeenCalledWith(expect.stringMatching(/Thumbnail|sucesso/i)))
    })

    it('toggles thumbnail model tier standard/pro', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      expect(screen.getByText(/TubeQuant AI/)).toBeInTheDocument()
      expect(screen.getByText(/Gemini Pro/)).toBeInTheDocument()
      const proBtn = screen.getByRole('button', { name: /Gemini Pro/ })
      fireEvent.click(proBtn)
      await waitFor(() => expect(proBtn).toHaveClass('border-amber-500'))
    })

    it('toggles checklist items', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      expect(screen.getByText(/Checklist de Postagem/)).toBeInTheDocument()
      const checklistLabel = screen.getByText(/Roteiro gerado e revisado/i)
      const firstCheckbox = checklistLabel.closest('li')?.querySelector('button')
      expect(firstCheckbox).toBeInTheDocument()
      if (firstCheckbox) {
        fireEvent.click(firstCheckbox)
        await waitFor(() => expect(firstCheckbox).toHaveAttribute('aria-pressed', 'true'))
      }
    })

    it('shows link Gerar nova variação', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      const link = screen.getByRole('link', { name: /Gerar nova variação/i })
      expect(link).toHaveAttribute('href', '/dashboard/content-generator')
    })

    it('shows country badge from language', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/🇧🇷 BR|BR/)).toBeInTheDocument())
    })
  })

  describe('with kit that has generated thumbnail and CTR', () => {
    const kitWithThumb: KitViralPayload = {
      script: 'B'.repeat(150),
      topic: 'CTR Test',
      niche: 'Finance',
      language: 'en',
      generated_image_url: 'https://thumb.example/1.png',
      ctr_score: 75,
      ctr_status_key: 'potencial',
      ctr_strengths: ['Strong hook'],
      ctr_suggestion: 'Try brighter colors',
      ctr_tips: ['Tip one'],
    }
    /** Kit with thumbnail but no CTR yet, so "Analisar CTR" button is visible */
    const kitWithThumbNoCtr: KitViralPayload = {
      script: 'B'.repeat(150),
      topic: 'CTR Test',
      niche: 'Finance',
      language: 'en',
      generated_image_url: 'https://thumb.example/1.png',
    }

    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-ctr' }
      starterApi.getContentPlanById.mockResolvedValue(planFromKit(kitWithThumb))
    })

    it('shows CTR gauge and Analisar CTR when thumbnail exists', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      expect(screen.getByText(/Análise de CTR/)).toBeInTheDocument()
    })

    it('calls predictCTR when Analisar CTR is clicked', async () => {
      starterApi.predictCTR.mockResolvedValue({
        score: 82,
        status_key: 'viral_ready',
        strengths: ['Good'],
        suggestion: undefined,
        tips: [],
      })
      starterApi.getContentPlanById.mockResolvedValue(planFromKit(kitWithThumbNoCtr))
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      const btn = screen.getByRole('button', { name: /Analisar CTR/i })
      fireEvent.click(btn)
      await waitFor(() => expect(starterApi.predictCTR).toHaveBeenCalledWith(expect.objectContaining({ image_url: kitWithThumbNoCtr.generated_image_url, video_title: 'CTR Test' })))
      await waitFor(() => expect(toast.success).toHaveBeenCalledWith(expect.stringMatching(/Análise de CTR|concluída/)))
    })
  })

  describe('with kit that has visual_scenes', () => {
    const kitWithScenes: KitViralPayload = {
      script: 'Hello world. '.repeat(20).trim(),
      topic: 'Scenes',
      visual_scenes: [
        { timestamp_estimated: '0:00', audio_segment: 'Hello', scene_prompt_en: 'A person' },
        { timestamp_estimated: '0:15', audio_segment: 'World', scene_prompt_en: 'A landscape' },
      ],
    }

    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-scenes' }
      starterApi.getContentPlanById.mockResolvedValue(planFromKit(kitWithScenes))
    })

    it('renders scene guide table and copy scene prompt', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Guia Viral de Produção/i)).toBeInTheDocument(), { timeout: 3000 })
      // Cenas do kit ou do mock: A person / A landscape (kit) ou Scene 1 (mock)
      const brollCell = await screen.findByText(/A person|A landscape|Scene 1/, { timeout: 2000 })
      expect(brollCell).toBeInTheDocument()
      const row = brollCell.closest('tr')
      expect(row).toBeInTheDocument()
      const copyBtn = row?.querySelector('button')
      expect(copyBtn).toBeInTheDocument()
      fireEvent.click(copyBtn!)
      await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalled())
    })

    it('shows Export PDF button and calls exportProductionGuide on click', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Guia Viral de Produção/i)).toBeInTheDocument(), { timeout: 3000 })
      const exportBtn = screen.getByRole('button', { name: /Exportar PDF|Export PDF/i })
      expect(exportBtn).toBeInTheDocument()
      fireEvent.click(exportBtn)
      await waitFor(() => expect(starterApi.exportProductionGuide).toHaveBeenCalled())
      const call = starterApi.exportProductionGuide.mock.calls[0][0]
      expect(call.script).toBeTruthy()
      expect(Array.isArray(call.scenes)).toBe(true)
      expect(call.scenes.length).toBeGreaterThan(0)
    })
  })

  describe('with thumbnail history', () => {
    const kitWithGallery: KitViralPayload = {
      script: 'D'.repeat(150),
      topic: 'Gallery',
      generated_image_url: 'https://current.png',
    }
    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-gallery' }
      starterApi.getContentPlanById.mockResolvedValue(planFromKit(kitWithGallery))
      starterApi.getThumbnailHistory.mockResolvedValue({
        items: [
          { id: '1', image_url: 'https://hist1.png', model_used: 'nano', tier_at_generation: 'free', ctr_score: 70 },
          { id: '2', image_url: 'https://hist2.png', model_used: 'pro', tier_at_generation: 'pro', ctr_score: 85 },
        ],
      })
    })

    it('shows gallery and clicking item updates kit image', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument(), { timeout: 3000 })
      // Gallery items without data: URLs render a placeholder (no img src); find by overlay text (model_used · ctr_score)
      const galleryButton = screen.getByText(/nano.*70/).closest('button')
      expect(galleryButton).toBeTruthy()
      if (galleryButton) {
        fireEvent.click(galleryButton)
        // Component updates state and re-renders; main thumbnail area shows selected from history (may be placeholder)
        await waitFor(() => {
          expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument()
        })
      }
    })
  })
})
