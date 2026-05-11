/**
 * Exercita exportações HTTP de `starter.ts` com `fetch` mockado (+82% cobertura global do ficheiro).
 */
import * as api from '@/lib/api/starter';

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: () => 'http://localhost:8000',
}));

const mockGetStoredToken = jest.fn();
jest.mock('@/lib/api/auth', () => ({
  getStoredToken: () => mockGetStoredToken(),
}));

function mockFetchRouter() {
  (global.fetch as jest.Mock).mockImplementation((input: RequestInfo | URL) => {
    const url = typeof input === 'string' ? input : String(input);
    const baseJson = (data: unknown) =>
      Promise.resolve({
        ok: true,
        status: 200,
        json: async () => data,
        blob: async () => new Blob(['%PDF'], { type: 'application/pdf' }),
      });
    const path = url.split('?')[0] ?? url;
    if (path.endsWith('/api/llm/export-production-guide')) return baseJson({});
    if (path.endsWith('/api/llm/generate'))
      return baseJson({ content: '1. UmNome\n2. OutroNome\n3. Terceiro\n' });
    if (url.includes('/image-task-status/'))
      return baseJson({
        task_id: 'tid',
        task_type: 'thumbnail',
        status: 'completed',
        progress: 100,
      });
    if (url.includes('/api/video/generated-video') || path.endsWith('.mp4'))
      return Promise.resolve({
        ok: true,
        status: 200,
        blob: async () => new Blob(['mp4']),
      });
    if (url.includes('/keyword-favorites')) return baseJson({ keywords: [] });
    if (url.includes('/outlier-favorites') && !url.includes('/outlier-favorites/'))
      return baseJson({ videos: [] });
    return baseJson({});
  });
}

describe('starter.ts cliente HTTP (smoke)', () => {
  beforeEach(() => {
    jest.spyOn(console, 'log').mockImplementation(() => {});
    mockGetStoredToken.mockReturnValue('tok');
    mockFetchRouter();
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  it('invoca endpoints principais com resposta OK', async () => {
    await api.getNiches({ limit: 10, category: 'Technology', sort_by: 'name', order: 'asc' });
    await api.matchNicheFromSignals({
      channel_title: 'c',
      channel_description: 'd',
      topic_categories: ['t'],
      pillar_labels: ['p'],
      sample_titles: ['s'],
      sample_descriptions: ['z'],
    });
    await api.getNicheById(1);
    await api.getSubnichesByNicheId(2, { limit: 5 });
    await api.getVideoFormatsBySubnicheId(3, { offset: 1 });
    await api.getNicheExampleChannels('Tech');
    await api.getNicheRpmBenchmark('Finance');
    await api.getNicheIntelligence(4);
    await api.getSubnicheIntelligence(5);
    await api.getLaunchRoadmap();
    await api.updateLaunchRoadmapTask({ task_id: 'day_1_niche', status: 'completed' });
    await api.getChannelConfigChecklist();
    await api.saveLaunchStateNiche(1, 2);
    await api.resetLaunchState();
    await api.listLaunches();
    await api.createLaunch({ name: 'L', target_market: 'BR' });
    await api.bootstrapLaunchFromChannel({
      channel_url_or_id: '@x',
      name: 'B',
      target_market: 'GLOBAL',
    });
    await api.archiveLaunch('la1');
    await api.deleteLaunch('la2');
    await api.unarchiveLaunch('la3');
    await api.setActiveLaunch('la4');
    await api.getKeywordFavorites('la5');
    await api.toggleKeywordFavorite('la6', 'kw', 1, 'up', 2, 3);
    await api.getOutlierFavorites('la7');
    await api.toggleOutlierFavorite('la8', 'vid', {
      title: 't',
      thumbnail_url: 'u',
      channel_title: 'c',
      view_count_text: '1K',
      published_time_text: '2024-01-01',
    });
    await api.getValidationProgress('la9');
    await api.markAlertViewed('la10');
    await api.incrementValidationSearch('la11');
    await api.updateLaunch('la12', { name: 'n', niche_id: 1, target_market: 'GLOBAL' });
    await api.getScrapedNiches();
    await api.getScrapedSubniches(1);
    await api.getRecommendations({
      goal: 'growth',
      time_available: 'high',
      country: 'BR',
      language: 'pt',
      experience_level: 'advanced',
    });
    await api.generateContentPlan({
      niche_id: '10',
      subniche_id: 11,
      period_days: 21,
      goal: 'income',
      format: 'long',
      effort: '1h',
      mode: 'authority',
    });
    await api.getContentPlanStatus();
    await api.getContentPlans({ limit: 20 });
    await api.getContentPlanById('plan-1');
    await api.createKitDraft({
      script: 'x',
      niche: 'n',
      topic: 't',
    });
    await api.updateContentPlanProgress('plan-1', {
      step: 's',
      status: 'completed',
    });
    await api.getContentPlanProgress('plan-1');
    await api.deleteContentPlan('plan-2');
    await api.generateDayVariation('plan-1', 9);
    await api.updatePlanDay('plan-1', 9, { videos: [] });
    await api.generatePlanDayIdeas('plan-1', 9, {
      reference_video_id: 'rv',
      hook_style: 'pergunta',
    });
    await api.generatePlanDayScripts('plan-1', 9, { reference_video_id: 'rv' }, 1);

    await api.generateVideoScript({
      niche: 'n',
      subniche: 's',
      duration_minutes: 10,
      style: 'educational',
      topic: 't',
    });
    await api.generateVideoTitles({
      topic: 't',
      niche: 'n',
      count: 5,
    });
    await api.generateVideoIdeas({
      niche: 'n',
      subniche: 's',
      content_type: 'tutorial',
    });
    await api.generateChannelNames('Tech');
    await api.generateKeywordSuggestions('nicho', 'Canal');
    await api.analyzeCTR({ title: 'T', niche: 'n' });
    await api.generateVisualScript('script longo '.repeat(20));
    await api.extractThumbnailText('roteiro', true, 'pt-BR');
    await api.predictCTR({ video_title: 'T', image_url: 'http://img' });
    await api.generateThumbnailAsync({
      title: 'T',
      niche: 'n',
      script: 's',
      model_tier: 'cloudflare',
    });
    await api.getImageTaskStatus('task-1');
    await api.waitImageTaskUntilTerminal('task-1', { intervalMs: 1, timeoutMs: 50 });
    await api.getMetaAiKitAvailability();
    await api.startMetaAiKitScene({ prompt: 'p', aspect_ratio: '16:9' });
    await api.startMetaAiKitImage({ prompt: 'p', project_id: 'proj' });
    await api.startMetaAiKitVideo({ prompt: 'p', source_image_id: 'img1' });
    await api.deleteKitViralSceneAssets({ image_ids: ['a'], video_ids: ['b'] });
    await api.getEffectiveVideoRenderStrategy();
    await api.generateFinalVideoFromJson({
      config: [],
      narration_path: '/audio/x.mp3',
      subtitles_paragraphs: ['a'],
    });
    await api.getVideoTaskStatus('vt1');
    await api.enqueueRenderStitch({
      segments: [
        {
          index: 0,
          audio_path: '/a.mp3',
          visual_path: '/v.mp4',
          duration_sec: 2,
        },
      ],
    });
    await api.getRenderStitchStatus('st1');

    const clickSpy = jest.fn();
    const origCreate = document.createElement.bind(document);
    jest.spyOn(document, 'createElement').mockImplementation((tag: string) => {
      if (tag === 'a') return { click: clickSpy, href: '', download: '' } as unknown as HTMLAnchorElement;
      return origCreate(tag as Parameters<typeof origCreate>[0]);
    });
    Object.assign(URL, {
      createObjectURL: jest.fn(() => 'blob:x'),
      revokeObjectURL: jest.fn(),
    });
    await api.downloadGeneratedVideo('/api/video/generated-video/out.mp4');

    await api.thumbnailPivotAsync({
      feedback: 'mais contraste',
      current_image_url: 'http://localhost:8000/api/llm/generated-image/x',
    });
    await api.getThumbnailVariations({
      video_title: 'T',
      niche: 'n',
      variations: 3,
      language: 'pt-BR',
    });
    await api.generateThumbnail({ title: 'T', niche: 'n', script: 's' });
    await api.generateImage({
      prompt: 'p',
      aspect_ratio: '9:16',
      project_id: 'proj',
      video_resolution: 'hd',
      normalize_to_video_frame: false,
    });
    await api.getThumbnailQuota();
    await api.getImageProvidersAvailability();
    await api.getThumbnailHistory({ project_id: 'p', limit: 10 });
    await api.deleteThumbnailFromHistory('hid');

    await api.exportProductionGuide({
      script: 's',
      scenes: [
        {
          timestamp_estimated: '0:00',
          audio_segment: 'a',
          scene_prompt_en: 'p',
        },
      ],
    });

    expect(global.fetch).toHaveBeenCalled();
    expect(clickSpy).toHaveBeenCalled();
  });

  it('getNicheExampleChannels e getNicheRpmBenchmark sem token devolvem cedo', async () => {
    mockGetStoredToken.mockReturnValue(null);
    await expect(api.getNicheExampleChannels('X')).resolves.toEqual({
      niche: 'X',
      example_channels: [],
    });
    await expect(api.getNicheRpmBenchmark('Y')).resolves.toBeNull();
  });

  it('matchNicheFromSignals propaga detail em 400', async () => {
    mockGetStoredToken.mockReturnValue('tok');
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 400,
      json: async () => ({ detail: 'sinais insuficientes' }),
    });
    await expect(api.matchNicheFromSignals({})).rejects.toThrow('sinais insuficientes');
  });
});
