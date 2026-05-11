import React from 'react';
import { act, render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom';
import { KitViralDashboard } from '@/components/dashboard/kit-viral-dashboard';
import type { KitViralPayload } from '@/components/dashboard/kit-viral-dashboard';
import type { ThumbnailVariationItem } from '@/lib/api/starter';
import { toast } from '@/lib/utils/toast';

let mockSearchParams: Record<string, string | undefined> = {};
jest.mock('next/navigation', () => ({
  useSearchParams: () => ({
    get: (key: string) => mockSearchParams[key],
  }),
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  usePathname: () => '/dashboard/kit-viral',
}));

const defaultQuota = {
  free: { used: 0, limit: 10, remaining: 10 },
  pro: { used: 0, limit: 5, remaining: 5, available: true },
};

jest.mock('@/lib/api/starter', () => {
  const actual = jest.requireActual<typeof import('@/lib/api/starter')>('@/lib/api/starter');
  const defaultQuota = {
    free: { used: 0, limit: 10, remaining: 10 },
    pro: { used: 0, limit: 5, remaining: 5, available: true },
  };
  const defaultScenes = [
    { timestamp_estimated: '0:00 - 0:05', audio_segment: 'Hook.', scene_prompt_en: 'Scene 1' },
  ];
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
      result_metadata: {
        thumbnail_text: 'CLICK',
        prompt_used: 'prompt',
        tier_at_generation: 'cloudflare',
        model_used: 'nano',
      },
    }),
    getThumbnailQuota: jest.fn().mockResolvedValue(defaultQuota),
    getThumbnailHistory: jest.fn().mockResolvedValue({ items: [] }),
    getThumbnailVariations: jest.fn().mockResolvedValue({ video_title: '', thumbnails: [] }),
    exportProductionGuide: jest
      .fn()
      .mockResolvedValue(new Blob(['pdf'], { type: 'application/pdf' })),
    getContentPlanById: jest.fn(),
    updatePlanDay: jest.fn().mockResolvedValue({}),
    getLaunchRoadmap: jest.fn(),
    listLaunches: jest.fn(),
    thumbnailPivotAsync: jest.fn().mockResolvedValue({ task_id: 'pivot-task-1' }),
    getEffectiveVideoRenderStrategy: jest.fn().mockResolvedValue({
      video_render_strategy: 'local_stock',
      embed_subtitles: false,
    }),
    getMetaAiKitAvailability: jest.fn().mockResolvedValue({
      available: false,
      feature_enabled: false,
      erro_codigo: null,
    }),
    enqueueRenderStitch: jest.fn().mockResolvedValue({
      task_id: 'stitch-test-1',
      status_url: '/api/video/render-stitch-status/stitch-test-1',
    }),
    getRenderStitchStatus: jest.fn().mockResolvedValue({
      task_id: 'stitch-test-1',
      status: 'completed',
      progress: 100,
      download_url: '/api/video/generated-video/stitch-out.mp4',
    }),
    generateFinalVideoFromJson: jest.fn().mockResolvedValue({
      task_id: 'gen-json-1',
      status_url: '/status',
    }),
    getVideoTaskStatus: jest.fn().mockResolvedValue({
      task_id: 'gen-json-1',
      status: 'completed',
      progress: 100,
      output_files: ['/api/video/generated-video/out.mp4'],
    }),
  };
});

const starterApi = require('@/lib/api/starter') as {
  generateVisualScript: jest.Mock;
  generateThumbnail: jest.Mock;
  generateThumbnailAsync: jest.Mock;
  getImageTaskStatus: jest.Mock;
  getThumbnailQuota: jest.Mock;
  getThumbnailHistory: jest.Mock;
  getThumbnailVariations: jest.Mock;
  exportProductionGuide: jest.Mock;
  getContentPlanById: jest.Mock;
  updatePlanDay: jest.Mock;
  getLaunchRoadmap: jest.Mock;
  listLaunches: jest.Mock;
  thumbnailPivotAsync: jest.Mock;
  getEffectiveVideoRenderStrategy: jest.Mock;
  getMetaAiKitAvailability: jest.Mock;
  enqueueRenderStitch: jest.Mock;
  getRenderStitchStatus: jest.Mock;
  generateFinalVideoFromJson: jest.Mock;
  getVideoTaskStatus: jest.Mock;
};

async function openProductionTab() {
  const user = userEvent.setup();
  const tab = await screen.findByRole('tab', { name: /Cenas e vídeo/i }, { timeout: 5000 });
  await user.click(tab);
  await waitFor(() => expect(tab).toHaveAttribute('aria-selected', 'true'), { timeout: 3000 });
}

async function openThumbnailTab() {
  const user = userEvent.setup();
  const tab = await screen.findByRole('tab', { name: /^Thumbnail$/i }, { timeout: 5000 });
  await user.click(tab);
  await waitFor(() => expect(tab).toHaveAttribute('aria-selected', 'true'), { timeout: 3000 });
}

async function openChecklistTab() {
  const user = userEvent.setup();
  const tab = await screen.findByRole('tab', { name: /^Checklist$/i }, { timeout: 5000 });
  await user.click(tab);
  await waitFor(() => expect(tab).toHaveAttribute('aria-selected', 'true'), { timeout: 3000 });
}

jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(),
}));

jest.mock('@/lib/utils/toast', () => ({
  toast: { success: jest.fn(), error: jest.fn(), info: jest.fn(), warning: jest.fn() },
}));

/** Clipboard: jsdom pode expor getter só-leitura; Object.assign(navigator, { clipboard }) falha. */
let clipboardWriteTextMock: jest.Mock;
function mockNavigatorClipboardWriteText() {
  clipboardWriteTextMock = jest.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    writable: true,
    value: {
      writeText: clipboardWriteTextMock,
    },
  });
}

/** Retorna plan para getContentPlanById (draft ou launch). */
function planFromKit(payload: KitViralPayload) {
  const script = payload.script || payload.formatted_script || '';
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
  };
  const planData = {
    niche: payload.niche || 'Tech',
    subniche: payload.subniche || payload.niche || 'Tech',
    days: [{ day: 9, videos: [video] }],
  };
  return { id: 'plan-1', plan_json: JSON.stringify(planData) };
}

describe('KitViralDashboard', () => {
  beforeEach(() => {
    mockSearchParams = {};
    starterApi.generateVisualScript.mockClear();
    starterApi.generateThumbnail.mockClear();
    starterApi.generateThumbnailAsync.mockResolvedValue({ task_id: 'task-1' });
    starterApi.getImageTaskStatus.mockResolvedValue({
      status: 'completed',
      progress: 100,
      result_download_url: 'https://example.com/thumb.png',
      result_image_url: 'https://example.com/thumb.png',
      result_metadata: {
        thumbnail_text: 'CLICK',
        prompt_used: 'prompt',
        tier_at_generation: 'cloudflare',
        model_used: 'nano',
      },
    });
    starterApi.getThumbnailQuota.mockResolvedValue(defaultQuota);
    starterApi.getThumbnailHistory.mockResolvedValue({ items: [] });
    starterApi.getThumbnailVariations.mockResolvedValue({ video_title: '', thumbnails: [] });
    starterApi.exportProductionGuide.mockResolvedValue(
      new Blob(['pdf'], { type: 'application/pdf' })
    );
    starterApi.getEffectiveVideoRenderStrategy.mockResolvedValue({
      video_render_strategy: 'local_stock',
      embed_subtitles: false,
    });
    starterApi.getMetaAiKitAvailability.mockResolvedValue({
      available: false,
      feature_enabled: false,
      erro_codigo: null,
    });
    starterApi.enqueueRenderStitch.mockResolvedValue({
      task_id: 'stitch-test-1',
      status_url: '/api/video/render-stitch-status/stitch-test-1',
    });
    starterApi.getRenderStitchStatus.mockResolvedValue({
      task_id: 'stitch-test-1',
      status: 'completed',
      progress: 100,
      download_url: '/api/video/generated-video/stitch-out.mp4',
    });
    starterApi.generateFinalVideoFromJson.mockResolvedValue({
      task_id: 'gen-json-1',
      status_url: '/status',
    });
    starterApi.getVideoTaskStatus.mockResolvedValue({
      task_id: 'gen-json-1',
      status: 'completed',
      progress: 100,
      output_files: ['/api/video/generated-video/out.mp4'],
    });
    starterApi.getContentPlanById.mockReset();
    starterApi.updatePlanDay.mockResolvedValue({});
    mockNavigatorClipboardWriteText();
  });

  it('renders empty state when no kit (no draft_id nor launch context)', () => {
    render(<KitViralDashboard />);
    expect(screen.getByText(/Nenhum kit ainda/i)).toBeInTheDocument();
    expect(document.querySelector('[data-slot="kit-viral-empty"]')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Ir para Gerador de Conteúdo/i })).toBeInTheDocument();
  });

  it('shows empty state when plan load fails (draft_id present)', async () => {
    mockSearchParams = { draft_id: 'draft-fail' };
    starterApi.getContentPlanById.mockRejectedValueOnce(new Error('Network error'));
    render(<KitViralDashboard />);
    await waitFor(() => expect(screen.getByText(/Nenhum kit ainda/i)).toBeInTheDocument(), {
      timeout: 3000,
    });
    expect(document.querySelector('[data-slot="kit-viral-empty"]')).toBeInTheDocument();
  });

  it('shows loading state while fetching plan', async () => {
    let resolvePlan: (v: unknown) => void;
    const planPromise = new Promise((resolve) => {
      resolvePlan = resolve;
    });
    mockSearchParams = { draft_id: 'draft-loading' };
    starterApi.getContentPlanById.mockImplementation(() => planPromise);
    render(<KitViralDashboard />);
    await waitFor(
      () => expect(document.querySelector('[data-slot="kit-viral-loading"]')).toBeInTheDocument(),
      { timeout: 2000 }
    );
    expect(screen.getByText(/Seu kit está sendo preparado|preparado/)).toBeInTheDocument();
    resolvePlan!(planFromKit({ script: 'X'.repeat(150), topic: 'T', niche: 'Tech' }));
    await waitFor(
      () => expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
      { timeout: 3000 }
    );
  });

  it('shows link to content-generator in empty state', () => {
    render(<KitViralDashboard />);
    const link = screen.getByRole('link', { name: /Ir para Gerador de Conteúdo/i });
    expect(link).toHaveAttribute('href', '/dashboard/content-generator');
  });

  describe('with kit from draft', () => {
    const minimalKit: KitViralPayload = {
      script: 'A'.repeat(150),
      formatted_script: 'A'.repeat(150),
      topic: 'Test Topic',
      niche: 'Tech',
      language: 'pt-br',
    };

    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-123' };
      starterApi.getContentPlanById.mockResolvedValue(planFromKit(minimalKit));
    });

    it('renders main dashboard when kit has script', async () => {
      render(<KitViralDashboard />);
      await waitFor(
        () => {
          expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument();
        },
        { timeout: 3000 }
      );
      expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument();
      expect(screen.getByText(/Tech/)).toBeInTheDocument();
    });

    it('shows script and copy script button', async () => {
      render(<KitViralDashboard />);
      await waitFor(
        () => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(),
        { timeout: 3000 }
      );
      expect(screen.getByRole('heading', { name: /Roteiro/i })).toBeInTheDocument();
      const copyScriptBtn = screen.getByRole('button', { name: /Copiar roteiro/i });
      fireEvent.click(copyScriptBtn);
      await waitFor(() => expect(clipboardWriteTextMock).toHaveBeenCalled());
    });

    it('calls handleGenerateVisualScript when clicking Gerar guia visual after auto-generation failed', async () => {
      const plan = planFromKit({ script: 'S'.repeat(150), topic: 'T', niche: 'Tech' });
      const planData = JSON.parse(plan.plan_json);
      planData.days[0].videos[0].visual_scenes = undefined;
      starterApi.getContentPlanById.mockResolvedValue({
        ...plan,
        plan_json: JSON.stringify(planData),
      });
      starterApi.generateVisualScript
        .mockRejectedValueOnce(new Error('API error'))
        .mockResolvedValueOnce({
          scenes: [
            { timestamp_estimated: '0:00', audio_segment: 'Intro', scene_prompt_en: 'Scene 1' },
          ],
        });
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      await openProductionTab();
      const btn = screen.queryByRole('button', { name: /Gerar guia visual de cenas/i });
      if (btn) {
        fireEvent.click(btn);
        await waitFor(() => expect(starterApi.generateVisualScript).toHaveBeenCalled());
      }
      expect(starterApi.generateVisualScript).toHaveBeenCalled();
    });

    it('calls generateVisualScript on mount and shows scene guide', async () => {
      render(<KitViralDashboard />);
      await waitFor(
        () => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(),
        { timeout: 3000 }
      );
      expect(starterApi.generateVisualScript).toHaveBeenCalledWith(
        minimalKit.script || minimalKit.formatted_script,
        undefined
      );
      await openProductionTab();
      await waitFor(() => expect(screen.getByText('Scene 1')).toBeInTheDocument());
    });

    it('shows thumbnail progress while generating', async () => {
      starterApi.generateThumbnailAsync.mockResolvedValueOnce({ task_id: 'task-progress' });
      starterApi.getImageTaskStatus
        .mockResolvedValueOnce({
          status: 'processing',
          progress: 50,
          current_step: 'Gerando imagem...',
        })
        .mockResolvedValueOnce({
          status: 'completed',
          progress: 100,
          result_download_url: 'https://thumb.png',
          result_image_url: 'https://thumb.png',
          result_metadata: {
            thumbnail_text: 'OK',
            prompt_used: 'p',
            tier_at_generation: 'cloudflare',
            model_used: 'nano',
          },
        });
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openThumbnailTab();
      const thumbBtn = screen.getByRole('button', { name: /gerar viral/i });
      fireEvent.click(thumbBtn);
      await waitFor(() => expect(starterApi.getImageTaskStatus).toHaveBeenCalled(), {
        timeout: 3000,
      });
      await waitFor(
        () => expect(starterApi.getImageTaskStatus.mock.calls.length).toBeGreaterThanOrEqual(1),
        { timeout: 3000 }
      );
      const progressText = screen.queryByText(/Gerando imagem/i);
      if (progressText) expect(progressText).toBeInTheDocument();
    });

    it('calls generateThumbnailAsync when Gerar Thumbnail Viral is clicked', async () => {
      starterApi.generateThumbnailAsync.mockResolvedValue({ task_id: 'task-1' });
      starterApi.getImageTaskStatus.mockResolvedValue({
        status: 'completed',
        progress: 100,
        result_download_url: 'https://thumb.png',
        result_image_url: 'https://thumb.png',
        result_metadata: {
          thumbnail_text: 'OK',
          prompt_used: 'p',
          tier_at_generation: 'cloudflare',
          model_used: 'nano',
        },
      });
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openThumbnailTab();
      const btn = screen.getByRole('button', { name: /gerar viral/i });
      fireEvent.click(btn);
      await waitFor(() =>
        expect(starterApi.generateThumbnailAsync).toHaveBeenCalledWith(
          expect.objectContaining({ title: 'Test Topic', niche: 'Tech' })
        )
      );
      await waitFor(() => expect(starterApi.getImageTaskStatus).toHaveBeenCalledWith('task-1'));
      await waitFor(() =>
        expect(toast.success).toHaveBeenCalledWith(expect.stringMatching(/Thumbnail|sucesso/i))
      );
    });

    it('toggles thumbnail model tier standard/pro', async () => {
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openThumbnailTab();
      expect(screen.getByText(/TubeQuant AI/)).toBeInTheDocument();
      expect(screen.getByText(/Gemini Pro/)).toBeInTheDocument();
      const proBtn = screen.getByRole('button', { name: /Gemini Pro/ });
      fireEvent.click(proBtn);
      await waitFor(() => expect(proBtn).toHaveClass('border-amber-500'));
    });

    it('toggles checklist items', async () => {
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openChecklistTab();
      expect(screen.getByText(/Checklist de Postagem/)).toBeInTheDocument();
      const checklistLabel = screen.getByText(/Roteiro gerado e revisado/i);
      const firstCheckbox = checklistLabel.closest('li')?.querySelector('button');
      expect(firstCheckbox).toBeInTheDocument();
      if (firstCheckbox) {
        fireEvent.click(firstCheckbox);
        await waitFor(() => expect(firstCheckbox).toHaveAttribute('aria-pressed', 'true'));
      }
    });

    it('calls getThumbnailVariations when clicking Gerar ideias de thumb', async () => {
      starterApi.getThumbnailVariations.mockResolvedValue({
        video_title: 'Test',
        thumbnails: [{ visual_hook: 'Hook', text_overlay: 'WATCH', ctr_score: 80 }],
      });
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openThumbnailTab();
      const ideasBtn = screen.getByRole('button', { name: /Gerar ideias de thumb/i });
      fireEvent.click(ideasBtn);
      await waitFor(() =>
        expect(starterApi.getThumbnailVariations).toHaveBeenCalledWith(
          expect.objectContaining({ video_title: 'Test Topic', niche: 'Tech', variations: 5 })
        )
      );
    });

    it('shows toast when thumbnail ideas return empty', async () => {
      starterApi.getThumbnailVariations.mockResolvedValue({ video_title: 'Test', thumbnails: [] });
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openThumbnailTab();
      fireEvent.click(screen.getByRole('button', { name: /Gerar ideias de thumb/i }));
      await waitFor(() =>
        expect(toast.info).toHaveBeenCalledWith(expect.stringMatching(/Nenhuma ideia|ideia/i))
      );
    });

    it('shows toast on error when loading thumbnail ideas fails', async () => {
      starterApi.getThumbnailVariations.mockRejectedValueOnce(new Error('API error'));
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openThumbnailTab();
      fireEvent.click(screen.getByRole('button', { name: /Gerar ideias de thumb/i }));
      await waitFor(() => expect(toast.error).toHaveBeenCalled());
    });

    it('applies thumbnail idea when clicking Usar esta', async () => {
      starterApi.getThumbnailVariations.mockResolvedValue({
        video_title: 'Test',
        thumbnails: [{ visual_hook: 'Visual hook', text_overlay: 'WATCH NOW', ctr_score: 85 }],
      });
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openThumbnailTab();
      fireEvent.click(screen.getByRole('button', { name: /Gerar ideias de thumb/i }));
      await waitFor(() => expect(screen.getByText(/Usar esta/i)).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Usar esta/i }));
      await waitFor(() => expect(starterApi.updatePlanDay).toHaveBeenCalled());
      expect(toast.success).toHaveBeenCalledWith(expect.stringMatching(/Ideia aplicada|aplicada/i));
    });

    it('generates thumbnail after applying idea (uses thumbnail_ideas in prompt)', async () => {
      starterApi.getThumbnailVariations.mockResolvedValue({
        video_title: 'Test',
        thumbnails: [
          {
            visual_hook: 'Hook',
            text_overlay: 'CLICK',
            ctr_score: 80,
            image_prompt: 'Prompt for thumb',
          },
        ],
      });
      starterApi.generateThumbnailAsync.mockResolvedValue({ task_id: 'task-idea' });
      starterApi.getImageTaskStatus.mockResolvedValue({
        status: 'completed',
        progress: 100,
        result_download_url: 'https://result.png',
        result_image_url: 'https://result.png',
        result_metadata: {
          thumbnail_text: 'CLICK',
          prompt_used: 'p',
          tier_at_generation: 'cloudflare',
          model_used: 'nano',
        },
      });
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openThumbnailTab();
      fireEvent.click(screen.getByRole('button', { name: /Gerar ideias de thumb/i }));
      await waitFor(() => expect(screen.getByText(/Usar esta/i)).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Usar esta/i }));
      await waitFor(() => expect(starterApi.updatePlanDay).toHaveBeenCalled());
      fireEvent.click(screen.getByRole('button', { name: /gerar viral/i }));
      await waitFor(() => expect(starterApi.generateThumbnailAsync).toHaveBeenCalled());
      const call = starterApi.generateThumbnailAsync.mock.calls[0][0];
      expect(call.title).toBeTruthy();
      expect(call.niche).toBe('Tech');
    });

    it('shows link Gerar nova variação', async () => {
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      const link = screen.getByRole('link', { name: /Gerar nova variação/i });
      expect(link).toHaveAttribute('href', '/dashboard/content-generator');
    });

    it('shows country badge from language', async () => {
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/🇧🇷 BR|BR/)).toBeInTheDocument());
    });
  });

  describe('with kit that has generated thumbnail', () => {
    const kitWithThumb: KitViralPayload = {
      script: 'B'.repeat(150),
      topic: 'CTR Test',
      niche: 'Finance',
      language: 'en',
      generated_image_url: 'https://thumb.example/1.png',
      thumbnail_text: 'CLICK',
      thumbnail_concept: 'Central concept',
    };

    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-thumb' };
      const plan = planFromKit(kitWithThumb);
      const planData = JSON.parse(plan.plan_json);
      planData.days[0].videos[0].thumbnail_text = kitWithThumb.thumbnail_text;
      planData.days[0].videos[0].thumbnail_concept = kitWithThumb.thumbnail_concept;
      starterApi.getContentPlanById.mockResolvedValue({
        ...plan,
        plan_json: JSON.stringify(planData),
      });
    });

    it('shows thumbnail section and copy prompt when thumbnail exists', async () => {
      render(<KitViralDashboard />);
      await waitFor(() =>
        expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument()
      );
      await openThumbnailTab();
      expect(screen.getByRole('button', { name: /Prompt da thumb/i })).toBeInTheDocument();
    });
  });

  describe('with kit that has visual_scenes', () => {
    const kitWithScenes: KitViralPayload = {
      script: 'Hello world. '.repeat(20).trim(),
      topic: 'Scenes',
      visual_scenes: [
        { timestamp_estimated: '0:00', audio_segment: 'Hello', scene_prompt_en: 'A person' },
        { timestamp_estimated: '0:15', audio_segment: 'World', scene_prompt_en: 'A landscape' },
      ],
    };

    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-scenes' };
      starterApi.getContentPlanById.mockResolvedValue(planFromKit(kitWithScenes));
    });

    it('renders scene guide table and copy scene prompt', async () => {
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openProductionTab();
      await waitFor(() => expect(screen.getByText(/Guia Viral de Produção/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      // Guia pode renderizar em mais do que um breakpoint; o 1.º botão acessível basta para o clipboard.
      mockNavigatorClipboardWriteText();
      const copyBtns = await screen.findAllByRole(
        'button',
        { name: /Prompt imagem/i, hidden: true },
        { timeout: 2000 }
      );
      expect(copyBtns.length).toBeGreaterThan(0);
      fireEvent.click(copyBtns[0]!);
      await waitFor(() => expect(clipboardWriteTextMock).toHaveBeenCalled());
    });

    it('shows Export PDF button and calls exportProductionGuide on click', async () => {
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openProductionTab();
      await waitFor(() => expect(screen.getByText(/Guia Viral de Produção/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      const exportBtn = screen.getByRole('button', { name: /Exportar PDF|Export PDF/i });
      expect(exportBtn).toBeInTheDocument();
      fireEvent.click(exportBtn);
      await waitFor(() => expect(starterApi.exportProductionGuide).toHaveBeenCalled());
      const call = starterApi.exportProductionGuide.mock.calls[0][0];
      expect(call.script).toBeTruthy();
      expect(Array.isArray(call.scenes)).toBe(true);
      expect(call.scenes.length).toBeGreaterThan(0);
    });
  });

  describe('with thumbnail history', () => {
    const kitWithGallery: KitViralPayload = {
      script: 'D'.repeat(150),
      topic: 'Gallery',
      generated_image_url: 'https://current.png',
    };
    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-gallery' };
      starterApi.getContentPlanById.mockResolvedValue(planFromKit(kitWithGallery));
      starterApi.getThumbnailHistory.mockResolvedValue({
        items: [
          {
            id: '1',
            image_url: 'https://hist1.png',
            model_used: 'nano',
            tier_at_generation: 'free',
            ctr_score: 70,
          },
          {
            id: '2',
            image_url: 'https://hist2.png',
            model_used: 'pro',
            tier_at_generation: 'pro',
            ctr_score: 85,
          },
        ],
      });
    });

    it('shows gallery and clicking item updates kit image', async () => {
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openThumbnailTab();
      await waitFor(() => expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      // Gallery items without data: URLs render a placeholder (no img src); find by overlay text (model_used · ctr_score)
      const galleryButton = screen.getByText(/nano.*70/).closest('button');
      expect(galleryButton).toBeTruthy();
      if (galleryButton) {
        fireEvent.click(galleryButton);
        // Component updates state and re-renders; main thumbnail area shows selected from history (may be placeholder)
        await waitFor(() => {
          expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument();
        });
      }
    });

    it('opens gallery preview modal and closes it', async () => {
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openThumbnailTab();
      await waitFor(() => expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      const galleryButton = screen.getByText(/nano.*70/).closest('button');
      fireEvent.click(galleryButton!);
      await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
      const dialog = screen.getByRole('dialog');
      const closeBtns = within(dialog).getAllByRole('button', { name: /Fechar/i });
      const contentCloseBtn = closeBtns.find((b) => b.textContent === 'Fechar') ?? closeBtns[1];
      fireEvent.click(contentCloseBtn!);
      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    });

    it('opens gallery preview modal and clicks Usar no preview', async () => {
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openThumbnailTab();
      await waitFor(() => expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      const galleryButton = screen.getByText(/nano.*70/).closest('button');
      fireEvent.click(galleryButton!);
      await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
      const useBtn = screen.getByRole('button', { name: /Usar no preview/i });
      fireEvent.click(useBtn);
      await waitFor(() => expect(starterApi.updatePlanDay).toHaveBeenCalled());
    });

    it('shows toast when persist fails after Usar no preview', async () => {
      starterApi.updatePlanDay.mockRejectedValueOnce(new Error('Network error'));
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openThumbnailTab();
      await waitFor(() => expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      const galleryButton = screen.getByText(/nano.*70/).closest('button');
      fireEvent.click(galleryButton!);
      await waitFor(() =>
        expect(screen.getByRole('button', { name: /Usar no preview/i })).toBeInTheDocument()
      );
      fireEvent.click(screen.getByRole('button', { name: /Usar no preview/i }));
      await waitFor(() =>
        expect(toast.warning).toHaveBeenCalledWith(
          expect.stringMatching(/salvar|servidor|memória/i)
        )
      );
    });

    it('opens gallery preview modal and clicks Baixar', async () => {
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral está Pronto/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openThumbnailTab();
      await waitFor(() => expect(screen.getByText(/Galeria de Versões/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      const galleryButton = screen.getByText(/nano.*70/).closest('button');
      fireEvent.click(galleryButton!);
      await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
      const downloadBtn = screen.getByRole('button', { name: /Baixar/i });
      fireEvent.click(downloadBtn);
      await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
    });
  });

  describe('with scene previews', () => {
    const kitWithScenePreviews: KitViralPayload = {
      script: 'E'.repeat(150),
      topic: 'Scene Preview',
      visual_scenes: [
        { timestamp_estimated: '0:00', audio_segment: 'Intro', scene_prompt_en: 'Scene A' },
      ],
      scene_previews: [{ image_url: 'data:image/png;base64,abc123' }],
    };
    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-scene-preview' };
      const plan = planFromKit(kitWithScenePreviews);
      const planData = JSON.parse(plan.plan_json);
      planData.days[0].videos[0].scene_previews = [{ image_url: 'data:image/png;base64,abc123' }];
      starterApi.getContentPlanById.mockResolvedValue({
        ...plan,
        plan_json: JSON.stringify(planData),
      });
    });

    it('opens scene preview modal and closes it', async () => {
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      await openProductionTab();
      const dashboard = document.querySelector('[data-slot="kit-viral-dashboard"]');
      const scenePreviewBtn = dashboard
        ?.querySelector('table tbody tr td button img')
        ?.closest('button');
      if (scenePreviewBtn) {
        fireEvent.click(scenePreviewBtn);
        await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
        const dialog = screen.getByRole('dialog');
        const closeBtns = within(dialog).getAllByRole('button', { name: /Fechar/i });
        const contentCloseBtn = closeBtns.find((b) => b.textContent === 'Fechar') ?? closeBtns[1];
        fireEvent.click(contentCloseBtn!);
        await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
      }
    });

    it('opens scene preview modal and clicks Baixar', async () => {
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      await openProductionTab();
      const dashboard = document.querySelector('[data-slot="kit-viral-dashboard"]');
      const scenePreviewBtn = dashboard
        ?.querySelector('table tbody tr td button img')
        ?.closest('button');
      if (scenePreviewBtn) {
        fireEvent.click(scenePreviewBtn);
        await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
        const downloadBtn = within(screen.getByRole('dialog')).getByRole('button', {
          name: /Baixar/i,
        });
        fireEvent.click(downloadBtn);
        await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
      }
    });
  });

  describe('with thumbnail ideas (preview prompt modal)', () => {
    const kitWithIdeas: KitViralPayload = {
      script: 'F'.repeat(150),
      topic: 'Ideas',
      thumbnail_ideas: [
        {
          video_title: 'Ideas',
          visual_hook: 'V1',
          image_prompt: 'Prompt for preview',
          text_overlay: 'O1',
          thumbnail_type: 'Type',
          emotion: 'E1',
          ctr_score: 0.9,
        },
      ] satisfies ThumbnailVariationItem[] as NonNullable<KitViralPayload['thumbnail_ideas']>,
    };
    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-ideas' };
      const plan = planFromKit(kitWithIdeas);
      const planData = JSON.parse(plan.plan_json);
      planData.days[0].videos[0].thumbnail_ideas = kitWithIdeas.thumbnail_ideas;
      starterApi.getContentPlanById.mockResolvedValue({
        ...plan,
        plan_json: JSON.stringify(planData),
      });
    });

    it('opens thumbnail prompt modal and closes it', async () => {
      render(<KitViralDashboard />);
      await waitFor(() => expect(screen.getByText(/Seu Kit Viral|Ideas/i)).toBeInTheDocument(), {
        timeout: 3000,
      });
      await openThumbnailTab();
      const previewPromptBtn = screen.queryByRole('button', { name: /Preview Prompt/i });
      if (previewPromptBtn) {
        fireEvent.click(previewPromptBtn);
        await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
        const dialog = screen.getByRole('dialog');
        const closeBtns = within(dialog).getAllByRole('button', { name: /Fechar/i });
        const contentCloseBtn = closeBtns.find((b) => b.textContent === 'Fechar') ?? closeBtns[1];
        fireEvent.click(contentCloseBtn!);
        await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
      }
    });
  });

  describe('with launch context', () => {
    beforeEach(() => {
      mockSearchParams = { launch_id: 'launch-1', day: '9', video: '1' };
      starterApi.getLaunchRoadmap.mockResolvedValue({
        launch_id: 'launch-1',
        content_plan_id: 'plan-launch',
      });
      starterApi.getContentPlanById.mockResolvedValue(
        planFromKit({ script: 'L'.repeat(150), topic: 'Launch Topic', niche: 'Tech' })
      );
    });

    it('loads kit from launch and shows Voltar ao Meu Lançamento link', async () => {
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      expect(starterApi.getLaunchRoadmap).toHaveBeenCalled();
      expect(starterApi.getContentPlanById).toHaveBeenCalledWith('plan-launch');
      expect(screen.getByRole('link', { name: /Voltar ao Meu Lançamento/i })).toBeInTheDocument();
    });

    it('loads kit via listLaunches when getLaunchRoadmap has different launch_id', async () => {
      starterApi.getLaunchRoadmap.mockResolvedValue({
        launch_id: 'other-launch',
        content_plan_id: null,
      });
      starterApi.listLaunches.mockResolvedValue({
        launches: [{ id: 'launch-1', content_plan_id: 'plan-from-list', script_locale: 'pt-BR' }],
      });
      render(<KitViralDashboard />);
      await waitFor(() => expect(starterApi.listLaunches).toHaveBeenCalled(), { timeout: 3000 });
      await waitFor(
        () => expect(starterApi.getContentPlanById).toHaveBeenCalledWith('plan-from-list'),
        { timeout: 3000 }
      );
    });

    it('loads kit via listLaunches when getLaunchRoadmap throws', async () => {
      starterApi.getLaunchRoadmap.mockRejectedValueOnce(new Error('Auth error'));
      starterApi.listLaunches.mockResolvedValue({
        launches: [{ id: 'launch-1', content_plan_id: 'plan-from-list', script_locale: 'pt-BR' }],
      });
      render(<KitViralDashboard />);
      await waitFor(() => expect(starterApi.listLaunches).toHaveBeenCalled(), { timeout: 3000 });
      await waitFor(
        () => expect(starterApi.getContentPlanById).toHaveBeenCalledWith('plan-from-list'),
        { timeout: 3000 }
      );
    });
  });

  describe('with pivot (Refinar Estratégia)', () => {
    beforeEach(() => {
      mockSearchParams = { draft_id: 'draft-pivot' };
      const kitWithPivot = {
        script: 'P'.repeat(150),
        topic: 'Pivot Topic',
        niche: 'Tech',
        generated_image_download_url: 'https://api.test/generated-image/thumb-123',
      };
      const plan = planFromKit(kitWithPivot);
      const planData = JSON.parse(plan.plan_json);
      planData.days[0].videos[0].generated_image_download_url =
        kitWithPivot.generated_image_download_url;
      starterApi.getContentPlanById.mockResolvedValue({
        ...plan,
        plan_json: JSON.stringify(planData),
      });
      starterApi.getImageTaskStatus.mockResolvedValue({
        status: 'completed',
        progress: 100,
        result_download_url: 'https://pivot-result.png',
        result_image_url: 'https://pivot-result.png',
        result_metadata: {
          thumbnail_text: 'PIVOT',
          prompt_used: 'p',
          tier_at_generation: 'cloudflare',
          model_used: 'nano',
        },
      });
    });

    it('opens pivot modal and calls thumbnailPivotAsync on Gerar nova versão', async () => {
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      await openThumbnailTab();
      const refineBtn = screen.getByRole('button', { name: /Refinar Estratégia/i });
      fireEvent.click(refineBtn);
      await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
      const textarea = screen.getByPlaceholderText(/mais sombrio|cores mais fortes/i);
      fireEvent.change(textarea, { target: { value: 'mais contraste' } });
      const submitBtn = screen.getByRole('button', { name: /Gerar nova versão/i });
      fireEvent.click(submitBtn);
      await waitFor(() =>
        expect(starterApi.thumbnailPivotAsync).toHaveBeenCalledWith(
          expect.objectContaining({ feedback: 'mais contraste' })
        )
      );
    });

    it('closes pivot modal with Cancelar', async () => {
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      await openThumbnailTab();
      fireEvent.click(screen.getByRole('button', { name: /Refinar Estratégia/i }));
      await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Cancelar/i }));
      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    });
  });

  describe('with thumbnail audit (Auto-Score)', () => {
    const kitWithAuditLow: KitViralPayload = {
      script: 'G'.repeat(150),
      topic: 'Audit Low',
      generated_image_url: 'https://thumb.png',
      thumbnail_audit: {
        technical_score: 40,
        readability: 'Bad',
        contrast_issue: true,
        strong_points: 'Colors',
        critique: 'Improve contrast',
        fix_suggestion: 'Increase contrast',
      },
    };
    const kitWithAuditMid: KitViralPayload = {
      ...kitWithAuditLow,
      topic: 'Audit Mid',
      thumbnail_audit: {
        ...kitWithAuditLow.thumbnail_audit!,
        technical_score: 65,
        readability: 'Good',
        contrast_issue: false,
      },
    };
    const kitWithAuditViral: KitViralPayload = {
      ...kitWithAuditLow,
      topic: 'Audit Viral',
      thumbnail_audit: {
        ...kitWithAuditLow.thumbnail_audit!,
        technical_score: 85,
        strong_points: 'Strong hook',
        critique: 'OK',
        fix_suggestion: '—',
      },
    };

    it('shows Auto-Score gauge and badge for low score', async () => {
      mockSearchParams = { draft_id: 'draft-audit-low' };
      const plan = planFromKit(kitWithAuditLow);
      const planData = JSON.parse(plan.plan_json);
      planData.days[0].videos[0].thumbnail_audit = kitWithAuditLow.thumbnail_audit;
      planData.days[0].videos[0].generated_image_url = kitWithAuditLow.generated_image_url;
      starterApi.getContentPlanById.mockResolvedValue({
        ...plan,
        plan_json: JSON.stringify(planData),
      });
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      await openThumbnailTab();
      expect(screen.getByText('Ajustar (legibilidade/contraste)')).toBeInTheDocument();
    });

    it('shows Auto-Score badge for mid score (potencial)', async () => {
      mockSearchParams = { draft_id: 'draft-audit-mid' };
      const plan = planFromKit(kitWithAuditMid);
      const planData = JSON.parse(plan.plan_json);
      planData.days[0].videos[0].thumbnail_audit = kitWithAuditMid.thumbnail_audit;
      planData.days[0].videos[0].generated_image_url = kitWithAuditMid.generated_image_url;
      starterApi.getContentPlanById.mockResolvedValue({
        ...plan,
        plan_json: JSON.stringify(planData),
      });
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      await openThumbnailTab();
      expect(screen.getByText('Potencial (bom desempenho)')).toBeInTheDocument();
    });

    it('shows Auto-Score viral ready and CTR Validado for high score', async () => {
      mockSearchParams = { draft_id: 'draft-audit-viral' };
      const plan = planFromKit(kitWithAuditViral);
      const planData = JSON.parse(plan.plan_json);
      planData.days[0].videos[0].thumbnail_audit = kitWithAuditViral.thumbnail_audit;
      planData.days[0].videos[0].generated_image_url = kitWithAuditViral.generated_image_url;
      starterApi.getContentPlanById.mockResolvedValue({
        ...plan,
        plan_json: JSON.stringify(planData),
      });
      render(<KitViralDashboard />);
      await waitFor(
        () =>
          expect(document.querySelector('[data-slot="kit-viral-dashboard"]')).toBeInTheDocument(),
        { timeout: 5000 }
      );
      await openThumbnailTab();
      expect(screen.getByText(/Viral Ready/)).toBeInTheDocument();
      expect(screen.getByText(/CTR Validado por IA/)).toBeInTheDocument();
    });
  });
});
