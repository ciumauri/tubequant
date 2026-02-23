import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { ChannelStatsPage } from '@/components/dashboard/channel-stats-page';
import * as channelsApi from '@/lib/api/channels';
import * as rankingApi from '@/lib/api/ranking';
import { toast } from '@/lib/utils/toast';

const mockPush = jest.fn();
const mockRouter = { push: mockPush };
jest.mock('next/navigation', () => ({
  useParams: jest.fn(() => ({})),
  useRouter: () => mockRouter,
}));

jest.mock('@/lib/api/channels');
jest.mock('@/lib/api/ranking');
jest.mock('@/lib/utils/toast');

const mockListChannels = channelsApi.listChannels as jest.MockedFunction<typeof channelsApi.listChannels>;
const mockGetChannelGrowthHistory = channelsApi.getChannelGrowthHistory as jest.MockedFunction<typeof channelsApi.getChannelGrowthHistory>;
const mockGetChannelGrade = rankingApi.getChannelGrade as jest.MockedFunction<typeof rankingApi.getChannelGrade>;
const mockGetSimilarChannels = rankingApi.getSimilarChannels as jest.MockedFunction<typeof rankingApi.getSimilarChannels>;
const mockCompareChannels = rankingApi.compareChannels as jest.MockedFunction<typeof rankingApi.compareChannels>;
const mockToast = toast as jest.Mocked<typeof toast>;

const mockChannel = {
  id: 'UC123',
  user_id: 'u1',
  title: 'Canal Teste',
  thumbnail_url: 'https://thumb.jpg',
  custom_url: 'canalteste',
  sub_count: 100000,
  view_count: 5000000,
  video_count: 200,
  category: 'Tecnologia',
  last_updated: '2024-01-01T00:00:00Z',
  avg_views_baseline: 5000,
  views_gained_7d: 10000,
  subscribers_gained_7d: 500,
  estimated_earnings_min_usd: 100,
  estimated_earnings_max_usd: 200,
};

const mockGrade = {
  grade: 'A',
  score: 85,
  factors: { growth_rate: 0.8, engagement_rate: 0.7, consistency: 0.9, quality_score: 0.85 },
  explanation: 'Bom canal',
};

const mockSimilarChannel = {
  channel_id: 'UC456',
  title: 'Canal Similar',
  thumbnail_url: '',
  sub_count: 80000,
  view_count: 4000000,
  video_count: 150,
  category: 'Tecnologia',
  grade: 'B+',
  global_rank: 10,
  category_rank: 5,
  country_rank: null,
  growth_7d: 2.5,
  growth_30d: 8,
  estimated_monthly_earnings: 80,
  created_at: '2024-01-01',
};

describe('ChannelStatsPage (real component)', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockToast.error = jest.fn();
    mockListChannels.mockResolvedValue([]);
    mockGetChannelGrade.mockResolvedValue(mockGrade);
    mockGetSimilarChannels.mockResolvedValue([mockSimilarChannel]);
    mockGetChannelGrowthHistory.mockResolvedValue([
      { date: '2024-01-01', view_count: 1000, sub_count: 50 },
    ]);
    mockCompareChannels.mockResolvedValue({
      channel1: mockChannel as never,
      channel2: mockChannel as never,
      comparison: {
        winner_subscribers: 'channel1',
        winner_views: 'channel1',
        winner_growth: 'channel1',
        winner_grade: 'channel1',
      },
    });
  });

  it('shows empty state when no channels and no id in URL', async () => {
    mockListChannels.mockResolvedValue([]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({});

    render(<ChannelStatsPage />);

    await waitFor(() => {
      expect(mockListChannels).toHaveBeenCalled();
    });

    await waitFor(() => {
      expect(screen.getByText('Estatísticas do Canal')).toBeInTheDocument();
      expect(screen.getByText(/Você ainda não tem canais rastreados/)).toBeInTheDocument();
      expect(screen.getByText('Ir para Rastreador de Canais')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Ir para Rastreador de Canais'));
    expect(mockPush).toHaveBeenCalledWith('/dashboard/rastreador-canais');
  });

  it('shows channel selector when list has multiple channels and no id', async () => {
    const ch2 = { ...mockChannel, id: 'UC456', title: 'Outro Canal' };
    mockListChannels.mockResolvedValue([mockChannel, ch2]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({});

    render(<ChannelStatsPage />);

    await waitFor(() => {
      expect(mockListChannels).toHaveBeenCalled();
    });

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument();
      expect(screen.getByText('Outro Canal')).toBeInTheDocument();
    });
  });

  it('loads and shows channel when one is selected from list', async () => {
    const ch2 = { ...mockChannel, id: 'UC456', title: 'Outro Canal' };
    mockListChannels.mockResolvedValue([mockChannel, ch2]);

    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({});

    render(<ChannelStatsPage />);

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Canal Teste'));

    await waitFor(() => {
      expect(mockGetChannelGrade).toHaveBeenCalledWith('UC123');
      expect(mockGetSimilarChannels).toHaveBeenCalledWith('UC123');
      expect(mockGetChannelGrowthHistory).toHaveBeenCalledWith('UC123', 30);
    });

    await waitFor(() => {
      expect(screen.getByText('Visão Geral')).toBeInTheDocument();
      expect(screen.getByText('Crescimento')).toBeInTheDocument();
      expect(screen.getByText('Canais Similares')).toBeInTheDocument();
      expect(screen.getByText('Comparar')).toBeInTheDocument();
      expect(screen.getByText('Métricas Principais')).toBeInTheDocument();
    });
  });

  it('with id in URL loads channel data and shows overview', async () => {
    mockListChannels.mockResolvedValue([mockChannel]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({ id: 'UC123' });

    render(<ChannelStatsPage />);

    await waitFor(() => {
      expect(mockListChannels).toHaveBeenCalled();
      expect(mockGetChannelGrade).toHaveBeenCalledWith('UC123');
    });

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument();
      expect(screen.getByText('A')).toBeInTheDocument();
      expect(screen.getByText('Nota')).toBeInTheDocument();
      expect(screen.getByText('Visão Geral')).toBeInTheDocument();
    });
  });

  it('switches to Crescimento tab and shows growth content', async () => {
    mockListChannels.mockResolvedValue([mockChannel]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({ id: 'UC123' });

    render(<ChannelStatsPage />);

    await waitFor(() => {
      expect(screen.getByText('Crescimento')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Crescimento'));

    await waitFor(() => {
      expect(screen.getByText('Histórico de Crescimento')).toBeInTheDocument();
    });
  });

  it('switches to Canais Similares tab', async () => {
    mockListChannels.mockResolvedValue([mockChannel]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({ id: 'UC123' });

    render(<ChannelStatsPage />);

    await waitFor(() => {
      expect(screen.getByText('Canais Similares')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Canais Similares'));

    await waitFor(() => {
      expect(screen.getByText('Canal Similar')).toBeInTheDocument();
    });
  });

  it('shows Trocar canal when not from route and multiple channels', async () => {
    const ch2 = { ...mockChannel, id: 'UC456', title: 'Outro Canal' };
    mockListChannels.mockResolvedValue([mockChannel, ch2]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({});

    render(<ChannelStatsPage />);

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Canal Teste'));

    await waitFor(() => {
      expect(screen.getByText('Trocar canal')).toBeInTheDocument();
    });
  });

  it('calls listChannels and shows toast on error when no id in URL', async () => {
    mockListChannels.mockRejectedValue(new Error('Network error'));
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({});

    render(<ChannelStatsPage />);

    await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
    await waitFor(() => {
      expect(mockToast.error).toHaveBeenCalledWith('Erro ao carregar canais', expect.any(Object));
    });
  });

  it('switches to Comparar tab and shows compare content', async () => {
    mockListChannels.mockResolvedValue([mockChannel]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({ id: 'UC123' });

    render(<ChannelStatsPage />);

    await waitFor(() => expect(screen.getByText('Comparar')).toBeInTheDocument());

    fireEvent.click(screen.getByText('Comparar'));

    await waitFor(() => {
      expect(mockCompareChannels).not.toHaveBeenCalled();
    });
  });

  it('when single channel in list sets selectedChannelId', async () => {
    mockListChannels.mockResolvedValue([mockChannel]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({});

    render(<ChannelStatsPage />);

    await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument();
    });
    await waitFor(() => {
      expect(mockGetChannelGrade).toHaveBeenCalledWith('UC123');
    });
  });

  it('shows growth history 30-day summary when history has 2+ entries', async () => {
    mockListChannels.mockResolvedValue([mockChannel]);
    mockGetChannelGrowthHistory.mockResolvedValue([
      { date: '2024-01-01', view_count: 1000, sub_count: 100 },
      { date: '2024-01-15', view_count: 2000, sub_count: 150 },
    ]);
    const useParams = require('next/navigation').useParams;
    useParams.mockReturnValue({ id: 'UC123' });

    render(<ChannelStatsPage />);

    await waitFor(() => {
      expect(mockGetChannelGrowthHistory).toHaveBeenCalledWith('UC123', 30);
    });
    await waitFor(() => {
      expect(screen.getByText('Inscritos ~30 dias (histórico)')).toBeInTheDocument();
    });
  });
});
