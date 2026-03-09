import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { KitViralDashboard, saveKitToStorage, KIT_VIRAL_STORAGE_KEY } from '@/components/dashboard/kit-viral-dashboard'
import type { KitViralPayload } from '@/components/dashboard/kit-viral-dashboard'
import { toast } from '@/lib/utils/toast'

jest.mock('next/navigation', () => ({
  useSearchParams: () => ({
    get: (_key: string) => undefined,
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
    predictCTR: jest.fn().mockResolvedValue({ score: 50, label: 'ok' }),
    getThumbnailQuota: jest.fn().mockResolvedValue(defaultQuota),
    getThumbnailHistory: jest.fn().mockResolvedValue({ items: [] }),
    extractThumbnailText: jest.fn().mockResolvedValue({ thumb_overlay_text: 'CLICK', options: ['CLICK'] }),
    exportProductionGuide: jest.fn().mockResolvedValue(new Blob(['pdf'], { type: 'application/pdf' })),
  }
})

const starterApi = require('@/lib/api/starter') as {
  generateVisualScript: jest.Mock
  generateThumbnail: jest.Mock
  predictCTR: jest.Mock
  getThumbnailQuota: jest.Mock
  getThumbnailHistory: jest.Mock
  extractThumbnailText: jest.Mock
  exportProductionGuide: jest.Mock
}

jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(),
}))

jest.mock('@/lib/utils/toast', () => ({
  toast: { success: jest.fn(), error: jest.fn(), info: jest.fn(), warning: jest.fn() },
}))

// Kit to return from sessionStorage.getItem (so component sees dashboard instead of empty state)
let kitToReturn: KitViralPayload | null = null

function setKitInStorage(payload: KitViralPayload) {
  kitToReturn = payload
  sessionStorage.setItem(KIT_VIRAL_STORAGE_KEY, JSON.stringify({ ...payload, updated_at: new Date().toISOString() }))
}

function mockSessionStorageGetItem(payload: KitViralPayload) {
  kitToReturn = payload
}

function installSessionStorageMock() {
  const orig = window.sessionStorage.getItem.bind(window.sessionStorage)
  window.sessionStorage.getItem = function (key: string) {
    if (key === KIT_VIRAL_STORAGE_KEY && kitToReturn != null) {
      return JSON.stringify({ ...kitToReturn, updated_at: new Date().toISOString() })
    }
    return orig(key)
  }
}

describe('KitViralDashboard', () => {
  let sessionStorageGetItemOriginal: Storage['getItem'] | null = null

  beforeEach(() => {
    starterApi.generateVisualScript.mockClear()
    starterApi.generateThumbnail.mockClear()
    starterApi.predictCTR.mockClear()
    starterApi.getThumbnailQuota.mockResolvedValue(defaultQuota)
    starterApi.getThumbnailHistory.mockResolvedValue({ items: [] })
    starterApi.extractThumbnailText.mockResolvedValue({ thumb_overlay_text: 'CLICK', options: ['CLICK'] })
    starterApi.exportProductionGuide.mockResolvedValue(new Blob(['pdf'], { type: 'application/pdf' }))
    kitToReturn = null
    sessionStorage.clear()
    // Restore sessionStorage.getItem if we patched it (from a previous "with kit" test)
    if (sessionStorageGetItemOriginal != null) {
      window.sessionStorage.getItem = sessionStorageGetItemOriginal
      sessionStorageGetItemOriginal = null
    }
    Object.assign(navigator, {
      clipboard: { writeText: jest.fn().mockResolvedValue(undefined) },
    })
  })

  it('renders empty state when no kit in storage', () => {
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

  describe('with kit in storage', () => {
    const minimalKit: KitViralPayload = {
      script: 'A'.repeat(150),
      formatted_script: 'A'.repeat(150),
      topic: 'Test Topic',
      niche: 'Tech',
      language: 'pt-br',
    }

    beforeEach(() => {
      setKitInStorage(minimalKit)
      mockSessionStorageGetItem(minimalKit)
      sessionStorageGetItemOriginal = window.sessionStorage.getItem.bind(window.sessionStorage)
      installSessionStorageMock()
    })
    afterEach(() => {
      if (sessionStorageGetItemOriginal) {
        window.sessionStorage.getItem = sessionStorageGetItemOriginal
        sessionStorageGetItemOriginal = null
      }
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
      expect(screen.getByText('Tech')).toBeInTheDocument()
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

    it('calls generateThumbnail when Gerar Thumbnail Viral is clicked', async () => {
      starterApi.generateThumbnail.mockResolvedValue({
        image_url: 'https://example.com/thumb.png',
        thumbnail_text: 'CLICK',
        prompt_used: 'prompt',
        tier_at_generation: 'free',
        model_used: 'nano',
        quota_remaining: 9,
      })
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      const btn = screen.getByRole('button', { name: /GERAR VIRAL/i })
      fireEvent.click(btn)
      await waitFor(() => expect(starterApi.generateThumbnail).toHaveBeenCalledWith(expect.objectContaining({ title: 'Test Topic', niche: 'Tech' })))
      await waitFor(() => expect(toast.success).toHaveBeenCalledWith(expect.stringMatching(/Thumbnail gerada|sucesso/)))
    })

    it('toggles thumbnail model tier standard/pro', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      expect(screen.getByText(/Standard \(Imagen 4/)).toBeInTheDocument()
      expect(screen.getByText(/Pro \(Nano Banana 2/)).toBeInTheDocument()
      const proBtn = screen.getByRole('button', { name: /Pro \(Nano Banana 2/ })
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
      setKitInStorage(kitWithThumb)
      mockSessionStorageGetItem(kitWithThumb)
      sessionStorageGetItemOriginal = window.sessionStorage.getItem.bind(window.sessionStorage)
      installSessionStorageMock()
    })
    afterEach(() => {
      if (sessionStorageGetItemOriginal) {
        window.sessionStorage.getItem = sessionStorageGetItemOriginal
        sessionStorageGetItemOriginal = null
      }
    })

    it('shows CTR gauge and Analisar CTR when thumbnail exists', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument())
      await waitFor(() => expect(screen.getByText(/Análise de Performance \(CTR\)|Analisar CTR/)).toBeInTheDocument())
    })

    it('calls predictCTR when Analisar CTR is clicked', async () => {
      starterApi.predictCTR.mockResolvedValue({
        score: 82,
        status_key: 'viral_ready',
        strengths: ['Good'],
        suggestion: undefined,
        tips: [],
      })
      setKitInStorage(kitWithThumbNoCtr)
      mockSessionStorageGetItem(kitWithThumbNoCtr)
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
      setKitInStorage(kitWithScenes)
      mockSessionStorageGetItem(kitWithScenes)
      sessionStorageGetItemOriginal = window.sessionStorage.getItem.bind(window.sessionStorage)
      installSessionStorageMock()
    })
    afterEach(() => {
      if (sessionStorageGetItemOriginal) {
        window.sessionStorage.getItem = sessionStorageGetItemOriginal
        sessionStorageGetItemOriginal = null
      }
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
      setKitInStorage(kitWithGallery)
      mockSessionStorageGetItem(kitWithGallery)
      sessionStorageGetItemOriginal = window.sessionStorage.getItem.bind(window.sessionStorage)
      installSessionStorageMock()
      starterApi.getThumbnailHistory.mockResolvedValue({
        items: [
          { id: '1', image_url: 'https://hist1.png', model_used: 'nano', tier_at_generation: 'free', ctr_score: 70 },
          { id: '2', image_url: 'https://hist2.png', model_used: 'pro', tier_at_generation: 'pro', ctr_score: 85 },
        ],
      })
    })
    afterEach(() => {
      if (sessionStorageGetItemOriginal) {
        window.sessionStorage.getItem = sessionStorageGetItemOriginal
        sessionStorageGetItemOriginal = null
      }
    })

    it('shows gallery and clicking item updates kit image', async () => {
      render(<KitViralDashboard />)
      await waitFor(() => expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument(), { timeout: 3000 })
      const buttons = document.querySelectorAll('[data-slot="kit-viral-dashboard"] button')
      const galleryButton = Array.from(buttons).find((b) => b.querySelector('img[src="https://hist1.png"]'))
      expect(galleryButton).toBeTruthy()
      if (galleryButton) {
        fireEvent.click(galleryButton)
        // Component updates state and re-renders; main thumbnail area should show selected image
        await waitFor(() => {
          const mainThumb = document.querySelector('[data-slot="kit-viral-dashboard"] img[src="https://hist1.png"]')
          expect(mainThumb).toBeInTheDocument()
        })
      }
    })
  })
})

describe('saveKitToStorage', () => {
  beforeEach(() => {
    sessionStorage.clear()
  })

  it('does not throw when called with payload', () => {
    expect(() => saveKitToStorage({ script: 'Hello', niche: 'Tech' })).not.toThrow()
  })

  it('does not throw when sessionStorage.setItem throws', () => {
    const setItem = sessionStorage.setItem.bind(sessionStorage)
    sessionStorage.setItem = jest.fn(() => {
      throw new Error('QuotaExceeded')
    })
    expect(() => saveKitToStorage({ script: 'x' })).not.toThrow()
    sessionStorage.setItem = setItem
  })
})
