import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import * as authContext from '@/lib/contexts/auth-context';
import { LocaleProvider } from '@/lib/contexts/locale-context';
import { ChannelModeling } from '@/components/dashboard/channel-modeling';
import * as channelsApi from '@/lib/api/channels';
import * as advancedFeatures from '@/lib/api/advanced-features';
import * as bootstrapLaunch from '@/lib/utils/bootstrap-launch-from-channel-model';
import { toast } from '@/lib/utils/toast';

const mockUseAuth = jest.fn();
jest.mock('@/lib/contexts/auth-context', () => {
  const actual = jest.requireActual<typeof import('@/lib/contexts/auth-context')>('@/lib/contexts/auth-context');
  return {
    ...actual,
    useAuth: () => mockUseAuth(),
  };
});

jest.mock('next/navigation', () => {
  const push = jest.fn();
  (globalThis as unknown as { __channelModelingRouterPush: jest.Mock }).__channelModelingRouterPush = push;
  return {
    usePathname: () => '/dashboard/channel-modeling',
    useRouter: () => ({ push, replace: jest.fn() }),
  };
});
jest.mock('@/lib/api/channels');
jest.mock('@/lib/api/advanced-features');
jest.mock('@/lib/utils/bootstrap-launch-from-channel-model');
jest.mock('@/lib/utils/toast');

const mockModelChannel = channelsApi.modelChannel as jest.MockedFunction<typeof channelsApi.modelChannel>;
const mockModelChannelStrategy = channelsApi.modelChannelStrategy as jest.MockedFunction<
  typeof channelsApi.modelChannelStrategy
>;
const mockEnrichChannelModelVideo = channelsApi.enrichChannelModelVideo as jest.MockedFunction<
  typeof channelsApi.enrichChannelModelVideo
>;
const mockGetChannelModelVideoComments = channelsApi.getChannelModelVideoComments as jest.MockedFunction<
  typeof channelsApi.getChannelModelVideoComments
>;
const mockGetEarningsEstimate = advancedFeatures.getEarningsEstimate as jest.MockedFunction<
  typeof advancedFeatures.getEarningsEstimate
>;
const mockBootstrapLaunchFromChannelModel =
  bootstrapLaunch.bootstrapLaunchFromChannelModel as jest.MockedFunction<
    typeof bootstrapLaunch.bootstrapLaunchFromChannelModel
  >;
const mockToast = toast as jest.Mocked<typeof toast>;

const defaultAuth = {
  user: null as { id: string; email: string; role: string; subscription_plan?: string } | null,
  isLoading: false,
  isAuthenticated: false,
  login: jest.fn(),
  logout: jest.fn(),
  refreshUser: jest.fn(),
};

const wrapper = ({ children }: { children: React.ReactNode }) => (
  <authContext.AuthProvider>
    <LocaleProvider>{children}</LocaleProvider>
  </authContext.AuthProvider>
);

function routerPush(): jest.Mock {
  return (globalThis as unknown as { __channelModelingRouterPush: jest.Mock }).__channelModelingRouterPush;
}

describe('ChannelModeling', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockUseAuth.mockReturnValue(defaultAuth);
    mockToast.success = jest.fn();
    mockToast.error = jest.fn();
    mockToast.warning = jest.fn();
    mockToast.info = jest.fn();
  });

  it('shows upgrade CTA when user has no creator/pro plan', async () => {
    render(<ChannelModeling />, { wrapper });

    await waitFor(() => {
      expect(screen.getByRole('link', { name: /Fazer upgrade para desbloquear/i })).toBeInTheDocument();
    });
  });

  describe('creator plan', () => {
    beforeEach(() => {
      mockUseAuth.mockReturnValue({
        ...defaultAuth,
        user: { id: '1', email: 'a@b.com', role: 'user', subscription_plan: 'creator' },
        isAuthenticated: true,
      });
      mockGetEarningsEstimate.mockResolvedValue({
        channel_id: 'x',
        period_days: 30,
        cpm: { min: 1, max: 3, avg: 2, country_code: 'BR' },
        earnings_monthly: { min_usd: 10, max_usd: 50, avg_usd: 30 },
        earnings_annual: { min_usd: 120, max_usd: 600, avg_usd: 360 },
        estimated_monthly_views: 100_000,
        confidence: 'medium',
      });
      mockBootstrapLaunchFromChannelModel.mockResolvedValue({
        launchId: 'launch-x',
        nicheMatched: true,
        nicheLabel: 'Tech › Sub',
        nicheMatchSource: 'lexical_niche',
      });
    });

    it('shows URL input and Gerar Raio-X button', async () => {
      render(<ChannelModeling />, { wrapper });
      await waitFor(() => {
        expect(screen.getByPlaceholderText(/youtube\.com\/@canal/)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument();
      });
    });

    it('shows toast when Gerar Raio-X clicked with empty URL', async () => {
      render(<ChannelModeling />, { wrapper });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: 'Gerar Raio-X' }));
      await waitFor(() => expect(mockToast.error).toHaveBeenCalledWith(expect.stringMatching(/URL|ID do canal|Cole/)));
    });

    it('calls modelChannel and shows result on success', async () => {
      const modelResponse = {
        channel_id: 'UCxyz',
        channel_title: 'Canal Modelo',
        channel_thumbnail_url: 'https://thumb.jpg',
        channel_subscriber_count: 100000,
        channel_video_count: 200,
        channel_view_count: 5000000,
        total_videos_analyzed: 50,
        trend: 'up' as const,
        pillars: [{ topic_label: 'Tech', share: 0.5, pct_views: 50, avg_views: 10000, video_count: 5 }],
        top_videos: [],
        suggested_titles: [],
      };
      mockModelChannel.mockResolvedValue(modelResponse);
      render(<ChannelModeling />, { wrapper });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument());
      const input = screen.getByPlaceholderText(/youtube\.com\/@canal/);
      fireEvent.change(input, { target: { value: 'https://youtube.com/@canal' } });
      fireEvent.click(screen.getByRole('button', { name: 'Gerar Raio-X' }));
      await waitFor(() => {
        expect(mockModelChannel).toHaveBeenCalledWith('https://youtube.com/@canal');
        expect(mockToast.success).toHaveBeenCalledWith(expect.stringMatching(/Raio-X|sucesso/));
      });
      await waitFor(() => expect(screen.getByText('Canal Modelo')).toBeInTheDocument());
    });

    it('shows modelError and toast when modelChannel rejects', async () => {
      mockModelChannel.mockRejectedValue(new Error('Canal inválido'));
      render(<ChannelModeling />, { wrapper });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument());
      const input = screen.getByPlaceholderText(/youtube\.com\/@canal/);
      fireEvent.change(input, { target: { value: 'https://youtube.com/@x' } });
      fireEvent.click(screen.getByRole('button', { name: 'Gerar Raio-X' }));
      await waitFor(() => {
        expect(screen.getByText('Canal inválido')).toBeInTheDocument();
        expect(mockToast.error).toHaveBeenCalledWith('Canal inválido');
      });
    });

    it('calls modelChannelStrategy and shows success when result has pillars', async () => {
      const modelResponse = {
        channel_id: 'UCxyz',
        channel_title: 'Canal Modelo',
        channel_thumbnail_url: 'https://thumb.jpg',
        channel_subscriber_count: 100000,
        channel_video_count: 200,
        channel_view_count: 5000000,
        total_videos_analyzed: 50,
        trend: 'stable' as const,
        pillars: [{ topic_label: 'Tech', share: 0.5, pct_views: 50, avg_views: 10000, video_count: 5 }],
        top_videos: [],
        suggested_titles: [],
      };
      mockModelChannel.mockResolvedValue(modelResponse);
      mockModelChannelStrategy.mockResolvedValue({
        suggested_strategy_titles: ['Estratégia A', 'Estratégia B', 'Estratégia C'],
      });
      render(<ChannelModeling />, { wrapper });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument());
      const input = screen.getByPlaceholderText(/youtube\.com\/@canal/);
      fireEvent.change(input, { target: { value: 'https://youtube.com/@canal' } });
      fireEvent.click(screen.getByRole('button', { name: 'Gerar Raio-X' }));
      await waitFor(() => expect(screen.getByText('Canal Modelo')).toBeInTheDocument());
      const strategyBtn = screen.getByRole('button', { name: /gerar estratégias/i });
      fireEvent.click(strategyBtn);
      await waitFor(() => {
        expect(mockModelChannelStrategy).toHaveBeenCalled();
        expect(mockToast.success).toHaveBeenCalledWith(expect.stringMatching(/ideias|estratégia/));
      });
    });

    it('mostra estimativa de ganhos após modelo carregado', async () => {
      const modelResponse = {
        channel_id: 'UCearn',
        channel_title: 'Canal $',
        channel_thumbnail_url: null,
        channel_subscriber_count: 5_000_000,
        channel_video_count: 100,
        channel_view_count: 9_000_000,
        total_videos_analyzed: 10,
        trend: 'up' as const,
        pillars: [{ topic_label: 'Tech', share: 1, pct_views: 100, avg_views: 1000, video_count: 10 }],
        top_videos: [
          {
            id: 'vid1',
            title: 'Vídeo um título longo '.repeat(5),
            view_count: 2_000_000,
            duration_seconds: 400,
            published_at: '2020-01-01T00:00:00.000Z',
            tags: ['alpha', 'beta', 'alpha'],
          },
          {
            id: 'vid2',
            title: 'Dois',
            view_count: 100_000,
            duration_seconds: 400,
            published_at: '2020-02-01T00:00:00.000Z',
          },
          {
            id: 'vid3',
            title: 'Três',
            view_count: 80_000,
            duration_seconds: 400,
            published_at: '2020-03-01T00:00:00.000Z',
          },
        ],
        suggested_titles: [],
      };
      mockModelChannel.mockResolvedValue(modelResponse);
      render(<ChannelModeling />, { wrapper });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument());
      fireEvent.change(screen.getByPlaceholderText(/youtube\.com\/@canal/), {
        target: { value: 'https://youtube.com/@earn' },
      });
      fireEvent.click(screen.getByRole('button', { name: 'Gerar Raio-X' }));
      await waitFor(() => expect(mockGetEarningsEstimate).toHaveBeenCalledWith('UCearn', undefined, 30));
      await waitFor(() => expect(screen.getByText(/RPM \(CPM est\.\)/)).toBeInTheDocument());
      await waitFor(() => expect(screen.getByText(/Frequência e horário/)).toBeInTheDocument());
      await waitFor(() => expect(screen.getByText(/alpha/)).toBeInTheDocument());
    });

    it('enriquece vídeo e carrega comentários', async () => {
      const modelResponse = {
        channel_id: 'UCenr',
        channel_title: 'C',
        channel_thumbnail_url: null,
        channel_subscriber_count: 1,
        channel_video_count: 1,
        channel_view_count: 1,
        total_videos_analyzed: 1,
        trend: 'stable' as const,
        pillars: [],
        top_videos: [{ id: 'vx', title: 'T', view_count: 1000, duration_seconds: 300, published_at: '2024-01-01' }],
        suggested_titles: [],
      };
      mockModelChannel.mockResolvedValue(modelResponse);
      mockEnrichChannelModelVideo.mockResolvedValue({
        transcript_available: true,
        structure: {
          pacing_label: 'fast_cuts',
          segments_per_minute: 12,
          hook_window_sec: 8,
          words_in_hook_ratio: 0.2,
          hints: ['dica'],
        },
        seo: { success: true, primary_keyword: 'kw', tags: 'a,b', viral_titles: ['t1'] },
      });
      mockGetChannelModelVideoComments.mockResolvedValue({
        unavailable_reason: null,
        items: [{ author: 'U', text: 'comentário' }],
      });
      render(<ChannelModeling />, { wrapper });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument());
      fireEvent.change(screen.getByPlaceholderText(/youtube\.com\/@canal/), {
        target: { value: 'https://youtube.com/@c' },
      });
      fireEvent.click(screen.getByRole('button', { name: 'Gerar Raio-X' }));
      await waitFor(() => expect(screen.getByRole('heading', { name: 'C' })).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /SEO \+ ritmo/i }));
      await waitFor(() => expect(screen.getByText(/Roteiro \/ ritmo/)).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Comunidade/i }));
      await waitFor(() => expect(screen.getByText('comentário')).toBeInTheDocument());
    });

    it('Criar lançamento chama bootstrap e navega', async () => {
      const modelResponse = {
        channel_id: 'UClaunch',
        channel_title: 'L',
        channel_thumbnail_url: null,
        channel_subscriber_count: 1,
        channel_video_count: 1,
        channel_view_count: 1,
        total_videos_analyzed: 1,
        trend: 'stable' as const,
        pillars: [],
        top_videos: [],
        suggested_titles: [],
      };
      mockModelChannel.mockResolvedValue(modelResponse);
      render(<ChannelModeling />, { wrapper });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument());
      fireEvent.change(screen.getByPlaceholderText(/youtube\.com\/@canal/), {
        target: { value: 'https://youtube.com/@l' },
      });
      fireEvent.click(screen.getByRole('button', { name: 'Gerar Raio-X' }));
      await waitFor(() => expect(screen.getByRole('button', { name: /Criar lançamento/i })).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Criar lançamento/i }));
      await waitFor(() => {
        expect(mockBootstrapLaunchFromChannelModel).toHaveBeenCalled();
        expect(routerPush()).toHaveBeenCalledWith(expect.stringContaining('launch_id=launch-x'));
      });
    });
  });
});
