import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { InsightsDashboard } from '@/components/dashboard/insights-dashboard';
import * as dashboardApi from '@/lib/api/dashboard';
import { toast } from '@/lib/utils/toast';

jest.mock('@/lib/api/dashboard');
jest.mock('@/lib/utils/toast');

const mockGetInsights = dashboardApi.getInsights as jest.MockedFunction<typeof dashboardApi.getInsights>;
const mockGetGrowthTimeline = dashboardApi.getGrowthTimeline as jest.MockedFunction<typeof dashboardApi.getGrowthTimeline>;
const mockGetChannelComparison = dashboardApi.getChannelComparison as jest.MockedFunction<typeof dashboardApi.getChannelComparison>;
const mockToast = toast as jest.Mocked<typeof toast>;

const mockInsights = {
  total_channels: 10,
  total_videos: 500,
  total_outliers: 25,
  avg_vph: 2500,
  top_performing_channel: {
    id: 'UC1',
    title: 'Canal Top VPH',
    avg_vph: 8000,
  },
  fastest_growing_channel: {
    id: 'UC2',
    title: 'Canal em Crescimento',
    views_gained_7d: 50000,
    subs_gained_7d: 1200,
  },
  content_distribution: {
    shorts: 150,
    longs: 350,
    shorts_percentage: 30,
  },
  category_breakdown: [
    { category: 'Tecnologia', avg_vph: 3000, total_channels: 4, total_videos: 200 },
    { category: 'Educação', avg_vph: 2000, total_channels: 3, total_videos: 150 },
  ],
  performance_trends: {
    improving: 4,
    stable: 3,
    declining: 3,
  },
};

const mockTimeline: Awaited<ReturnType<typeof dashboardApi.getGrowthTimeline>> = [
  { date: '2024-01-01', total_views: 100000, total_subscribers: 5000 },
  { date: '2024-01-02', total_views: 105000, total_subscribers: 5100 },
];

const mockComparison: Awaited<ReturnType<typeof dashboardApi.getChannelComparison>> = [
  {
    id: 'UC1',
    title: 'Canal A',
    thumbnail_url: null,
    total_videos: 100,
    total_views: 1000000,
    avg_vph: 5000,
    outliers_count: 10,
    views_gained_7d: 5000,
    subs_gained_7d: 100,
    last_updated: '2024-01-01',
  },
];

describe('InsightsDashboard', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockGetInsights.mockResolvedValue(mockInsights);
    mockGetGrowthTimeline.mockResolvedValue(mockTimeline);
    mockGetChannelComparison.mockResolvedValue(mockComparison);
    mockToast.error = jest.fn();
  });

  it('shows skeleton while loading', () => {
    mockGetInsights.mockImplementation(() => new Promise(() => {}));

    render(<InsightsDashboard />);

    expect(screen.queryByText('Painel de Insights Estratégicos')).not.toBeInTheDocument();
    expect(document.querySelector('.animate-pulse')).toBeInTheDocument();
  });

  it('shows error and retry button on fetch failure', async () => {
    mockGetInsights.mockRejectedValue(new Error('Falha na API'));

    render(<InsightsDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Falha na API')).toBeInTheDocument();
      expect(screen.getByText('Tentar novamente')).toBeInTheDocument();
      expect(mockToast.error).toHaveBeenCalledWith('Erro ao carregar insights', { description: 'Falha na API' });
    });

    mockGetInsights.mockResolvedValue(mockInsights);
    fireEvent.click(screen.getByText('Tentar novamente'));

    await waitFor(() => {
      expect(mockGetInsights).toHaveBeenCalledTimes(2);
      expect(screen.getByText('Painel de Insights Estratégicos')).toBeInTheDocument();
    });
  });

  it('renders header and overview cards when data loads', async () => {
    render(<InsightsDashboard />);

    await waitFor(() => {
      expect(mockGetInsights).toHaveBeenCalled();
      expect(mockGetGrowthTimeline).toHaveBeenCalledWith(30);
      expect(mockGetChannelComparison).toHaveBeenCalled();
    });

    await waitFor(() => {
      expect(screen.getByText('Painel de Insights Estratégicos')).toBeInTheDocument();
      expect(screen.getByText('Métricas consolidadas para análise estratégica dos seus canais')).toBeInTheDocument();
      expect(screen.getByText('Canais Rastreados')).toBeInTheDocument();
      expect(screen.getByText('10')).toBeInTheDocument();
      expect(screen.getByText('Total de Vídeos')).toBeInTheDocument();
      expect(screen.getByText('Outliers Detectados')).toBeInTheDocument();
      expect(screen.getByText('25')).toBeInTheDocument();
      expect(screen.getByText('VPH Médio')).toBeInTheDocument();
    });
  });

  it('renders top performing channel and fastest growing', async () => {
    render(<InsightsDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Canal com Maior VPH')).toBeInTheDocument();
      expect(screen.getByText('Canal Top VPH')).toBeInTheDocument();
      expect(screen.getByText(/8\.0K views\/hora em média/)).toBeInTheDocument();
      expect(screen.getByText('Maior Crescimento (7d)')).toBeInTheDocument();
      expect(screen.getByText('Canal em Crescimento')).toBeInTheDocument();
      expect(screen.getByText(/50\.0K views/)).toBeInTheDocument();
      expect(screen.getByText(/1\.2K inscritos/)).toBeInTheDocument();
    });
  });

  it('renders content distribution section', async () => {
    render(<InsightsDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Distribuição de Conteúdo')).toBeInTheDocument();
      expect(screen.getByText('150')).toBeInTheDocument();
      expect(screen.getByText('350')).toBeInTheDocument();
      expect(screen.getByText('Shorts')).toBeInTheDocument();
      expect(screen.getByText('Vídeos Longos')).toBeInTheDocument();
      expect(screen.getByText('30%')).toBeInTheDocument();
      expect(screen.getByText('% Shorts')).toBeInTheDocument();
    });
  });

  it('renders performance trends when total > 0', async () => {
    render(<InsightsDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Tendências de Performance')).toBeInTheDocument();
      expect(screen.getByText('Em Alta')).toBeInTheDocument();
      expect(screen.getByText('Estáveis')).toBeInTheDocument();
      expect(screen.getByText('Em Queda')).toBeInTheDocument();
    });
  });

  it('renders category breakdown when present', async () => {
    render(<InsightsDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Breakdown por Categoria')).toBeInTheDocument();
      expect(screen.getByText('Tecnologia')).toBeInTheDocument();
      expect(screen.getByText('Educação')).toBeInTheDocument();
      expect(screen.getByText('4 canais')).toBeInTheDocument();
      expect(screen.getByText('3 canais')).toBeInTheDocument();
    });
  });

  it('shows empty state for top performer when null', async () => {
    mockGetInsights.mockResolvedValue({
      ...mockInsights,
      top_performing_channel: null,
      fastest_growing_channel: null,
    });

    render(<InsightsDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Nenhum canal com dados de VPH')).toBeInTheDocument();
      expect(screen.getByText('Dados de crescimento insuficientes')).toBeInTheDocument();
    });
  });
});
