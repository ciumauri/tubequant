import type { ChannelModelResponse } from '@/lib/api/channels';
import {
  bootstrapLaunchFromChannelModel,
  createLaunchFromChannelUrlLikeDiscovery,
} from '@/lib/utils/bootstrap-launch-from-channel-model';

const mockAddChannel = jest.fn();
const mockModelChannel = jest.fn();
const mockBootstrapLaunchFromChannel = jest.fn();
const mockMatchNicheFromSignals = jest.fn();
const mockMarkAlertViewed = jest.fn();
const mockSaveLaunchStateNiche = jest.fn();
const mockToggleKeywordFavorite = jest.fn();
const mockToggleOutlierFavorite = jest.fn();
const mockUpdateLaunch = jest.fn();
const mockUpdateLaunchRoadmapTask = jest.fn();
const mockAutoCategorizeChannel = jest.fn();

jest.mock('@/lib/api/channels', () => ({
  addChannel: (...a: unknown[]) => mockAddChannel(...a),
  modelChannel: (...a: unknown[]) => mockModelChannel(...a),
}));

jest.mock('@/lib/api/starter', () => ({
  bootstrapLaunchFromChannel: (...a: unknown[]) => mockBootstrapLaunchFromChannel(...a),
  matchNicheFromSignals: (...a: unknown[]) => mockMatchNicheFromSignals(...a),
  markAlertViewed: (...a: unknown[]) => mockMarkAlertViewed(...a),
  saveLaunchStateNiche: (...a: unknown[]) => mockSaveLaunchStateNiche(...a),
  toggleKeywordFavorite: (...a: unknown[]) => mockToggleKeywordFavorite(...a),
  toggleOutlierFavorite: (...a: unknown[]) => mockToggleOutlierFavorite(...a),
  updateLaunch: (...a: unknown[]) => mockUpdateLaunch(...a),
  updateLaunchRoadmapTask: (...a: unknown[]) => mockUpdateLaunchRoadmapTask(...a),
}));

jest.mock('@/lib/utils/category-auto', () => ({
  autoCategorizeChannel: (...a: unknown[]) => mockAutoCategorizeChannel(...a),
}));

const minimalModel = (): ChannelModelResponse =>
  ({
    channel_id: 'UCabc',
    channel_title: 'Meu Canal Longo Nome Para Keywords',
    channel_description: 'desc',
    channel_topic_categories: [],
    pillars: [{ topic_label: 'Tech' }, { topic_label: 'Gaming' }],
    top_videos: [
      {
        id: 'v1',
        title: 'T1',
        description: 'd',
        view_count: 2_000_000,
        duration_seconds: 400,
        published_at: '2024-06-01',
      },
      { id: 'v2', title: 'T2', view_count: 500, duration_seconds: 400 },
    ],
  }) as ChannelModelResponse;

describe('bootstrapLaunchFromChannelModel', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockBootstrapLaunchFromChannel.mockResolvedValue({
      id: 'launch-1',
      niche_id: 10,
      subniche_id: 20,
      niche_name: 'Tech',
      subniche_name: 'Gadgets',
    });
    mockMatchNicheFromSignals.mockResolvedValue({
      niche_id: 5,
      subniche_id: 6,
      niche_name: 'Match',
      subniche_name: 'Sub',
      matched_by: 'subniche',
    });
    mockAutoCategorizeChannel.mockReturnValue('education');
    mockAddChannel.mockResolvedValue(undefined);
    mockMarkAlertViewed.mockResolvedValue(undefined);
    mockSaveLaunchStateNiche.mockResolvedValue(undefined);
    mockToggleKeywordFavorite.mockResolvedValue(undefined);
    mockToggleOutlierFavorite.mockResolvedValue(undefined);
    mockUpdateLaunch.mockResolvedValue(undefined);
    mockUpdateLaunchRoadmapTask.mockResolvedValue(undefined);
  });

  it('usa nicho do bootstrap quando niche_id vem preenchido', async () => {
    const r = await bootstrapLaunchFromChannelModel(minimalModel());
    expect(r.launchId).toBe('launch-1');
    expect(r.nicheMatched).toBe(true);
    expect(r.nicheLabel).toBe('Tech › Gadgets');
    expect(r.nicheMatchSource).toBe('lexical_subniche');
    expect(mockMatchNicheFromSignals).not.toHaveBeenCalled();
    expect(mockToggleOutlierFavorite).toHaveBeenCalled();
  });

  it('sem niche_id no launch chama matchNicheFromSignals e updateLaunch', async () => {
    mockBootstrapLaunchFromChannel.mockResolvedValueOnce({
      id: 'launch-2',
      niche_id: null,
      subniche_id: null,
      niche_name: null,
      subniche_name: null,
    });
    const r = await bootstrapLaunchFromChannelModel(minimalModel());
    expect(mockMatchNicheFromSignals).toHaveBeenCalled();
    expect(mockUpdateLaunch).toHaveBeenCalledWith(
      'launch-2',
      expect.objectContaining({ niche_id: 5, subniche_id: 6 })
    );
    expect(r.nicheMatchSource).toBe('lexical_subniche');
  });

  it('matched_by opportunity_fallback define fonte', async () => {
    mockBootstrapLaunchFromChannel.mockResolvedValueOnce({
      id: 'launch-3',
      niche_id: null,
    });
    mockMatchNicheFromSignals.mockResolvedValueOnce({
      niche_id: 1,
      niche_name: 'N',
      matched_by: 'opportunity_fallback',
    });
    const r = await bootstrapLaunchFromChannelModel(minimalModel());
    expect(r.nicheMatchSource).toBe('opportunity_fallback');
  });

  it('match falha → nicheMatched false', async () => {
    mockBootstrapLaunchFromChannel.mockResolvedValueOnce({ id: 'launch-4', niche_id: null });
    mockMatchNicheFromSignals.mockRejectedValueOnce(new Error('net'));
    const r = await bootstrapLaunchFromChannelModel(minimalModel());
    expect(r.nicheMatched).toBe(false);
    expect(r.nicheLabel).toBeUndefined();
  });

  it('skipAddToTracker não chama addChannel', async () => {
    await bootstrapLaunchFromChannelModel(minimalModel(), { skipAddToTracker: true });
    expect(mockAddChannel).not.toHaveBeenCalled();
  });

  it('nome custom e target_market GLOBAL', async () => {
    await bootstrapLaunchFromChannelModel(minimalModel(), { name: '  Meu nome  ', target_market: 'GLOBAL' });
    expect(mockBootstrapLaunchFromChannel).toHaveBeenCalledWith(
      expect.objectContaining({ name: 'Meu nome', target_market: 'GLOBAL' })
    );
  });

  it('createLaunchFromChannelUrlLikeDiscovery encadeia model + bootstrap', async () => {
    mockModelChannel.mockResolvedValueOnce(minimalModel());
    await createLaunchFromChannelUrlLikeDiscovery('@x', { name: 'L', target_market: 'BR' });
    expect(mockModelChannel).toHaveBeenCalledWith('@x');
    expect(mockBootstrapLaunchFromChannel).toHaveBeenCalled();
  });
});
