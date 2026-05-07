import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import * as authContext from '@/lib/contexts/auth-context';
import { LocaleProvider } from '@/lib/contexts/locale-context';
import { ChannelModeling } from '@/components/dashboard/channel-modeling';
import * as channelsApi from '@/lib/api/channels';
import { toast } from '@/lib/utils/toast';

const mockUseAuth = jest.fn();
jest.mock('@/lib/contexts/auth-context', () => {
  const actual = jest.requireActual<typeof import('@/lib/contexts/auth-context')>('@/lib/contexts/auth-context');
  return {
    ...actual,
    useAuth: () => mockUseAuth(),
  };
});

jest.mock('next/navigation', () => ({
  usePathname: () => '/dashboard/channel-modeling',
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
}));
jest.mock('@/lib/api/channels');
jest.mock('@/lib/utils/toast');

const mockModelChannel = channelsApi.modelChannel as jest.MockedFunction<typeof channelsApi.modelChannel>;
const mockModelChannelStrategy = channelsApi.modelChannelStrategy as jest.MockedFunction<
  typeof channelsApi.modelChannelStrategy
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
  });
});
