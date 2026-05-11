import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { BancoTitulos } from '@/components/dashboard/banco-titulos';
import * as dashboardApi from '@/lib/api/dashboard';
import * as channelsApi from '@/lib/api/channels';
import { toast } from '@/lib/utils/toast';

jest.mock('@/lib/api/dashboard');
jest.mock('@/lib/api/channels');
jest.mock('@/lib/utils/toast');

const mockGetOutlierTitles = dashboardApi.getOutlierTitles as jest.MockedFunction<typeof dashboardApi.getOutlierTitles>;
const mockExportOutlierTitlesToCSV = dashboardApi.exportOutlierTitlesToCSV as jest.MockedFunction<typeof dashboardApi.exportOutlierTitlesToCSV>;
const mockListChannels = channelsApi.listChannels as jest.MockedFunction<typeof channelsApi.listChannels>;
const mockToast = toast as jest.Mocked<typeof toast>;

const mockTitles = [
  {
    id: 't1',
    title: 'Como viralizar no YouTube em 2024',
    channel_title: 'Canal Tech',
    last_vph: 15000,
    total_views: 500000,
    published_at: '2024-01-15',
    is_short: false,
  },
  {
    id: 't2',
    title: 'Short que bombou',
    channel_title: 'Canal Shorts',
    last_vph: 8000,
    total_views: 200000,
    published_at: '2024-02-01',
    is_short: true,
  },
];

const mockChannels = [
  { id: 'UC1', title: 'Canal Tech', thumbnail_url: null, custom_url: null, category: null, sub_count: 1000, view_count: 50000, video_count: 100, user_id: 'u1', avg_views_baseline: 500, views_gained_7d: 100, subscribers_gained_7d: 10, estimated_earnings_min_usd: null, estimated_earnings_max_usd: null, last_updated: '' },
];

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

describe('BancoTitulos', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockGetOutlierTitles.mockResolvedValue([]);
    mockListChannels.mockResolvedValue(mockChannels);
    mockToast.error = jest.fn();
    mockToast.success = jest.fn();
    mockNavigatorClipboardWriteText();
  });

  it('renders header and filter panel', async () => {
    mockGetOutlierTitles.mockResolvedValue([]);
    render(<BancoTitulos />);

    await waitFor(() => {
      expect(mockGetOutlierTitles).toHaveBeenCalled();
    });

    expect(screen.getByText('Filtros Avançados')).toBeInTheDocument();
  });

  it('shows loading then list of titles', async () => {
    mockGetOutlierTitles.mockResolvedValue(mockTitles);

    render(<BancoTitulos />);

    await waitFor(() => {
      expect(mockGetOutlierTitles).toHaveBeenCalled();
    });

    await waitFor(() => {
      expect(screen.getByText('Como viralizar no YouTube em 2024')).toBeInTheDocument();
      expect(screen.getByText('Short que bombou')).toBeInTheDocument();
      expect(screen.getByText('Canal Tech')).toBeInTheDocument();
      expect(screen.getByText('2 títulos')).toBeInTheDocument();
    });
  });

  it('shows empty state when no titles', async () => {
    mockGetOutlierTitles.mockResolvedValue([]);

    render(<BancoTitulos />);

    await waitFor(() => {
      expect(screen.getByText('Nenhum título encontrado')).toBeInTheDocument();
      expect(screen.getByText(/Nenhum título encontrado com os [Ff]iltros/)).toBeInTheDocument();
    });
  });

  it('shows error and retry button on fetch error', async () => {
    mockGetOutlierTitles.mockRejectedValue(new Error('Erro de rede'));

    render(<BancoTitulos />);

    await waitFor(() => {
      expect(screen.getByText('Erro de rede')).toBeInTheDocument();
      expect(mockToast.error).toHaveBeenCalledWith('Erro ao carregar títulos', { description: 'Erro de rede' });
    });

    mockGetOutlierTitles.mockResolvedValue(mockTitles);
    fireEvent.click(screen.getByText('Tentar novamente'));

    await waitFor(() => {
      expect(mockGetOutlierTitles).toHaveBeenCalledTimes(2);
      expect(screen.getByText('Como viralizar no YouTube em 2024')).toBeInTheDocument();
    });
  });

  it('calls apply filters when applying from panel', async () => {
    mockGetOutlierTitles.mockResolvedValue(mockTitles);
    render(<BancoTitulos />);

    await waitFor(() => {
      expect(mockGetOutlierTitles).toHaveBeenCalled();
    });

    fireEvent.click(screen.getByText('Filtros Avançados'));
    await waitFor(() => {
      expect(screen.getByText('Aplicar Filtros')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Aplicar Filtros'));

    await waitFor(() => {
      expect(mockGetOutlierTitles).toHaveBeenCalledTimes(2);
    });
  });

  it('copies title to clipboard and shows success', async () => {
    mockGetOutlierTitles.mockResolvedValue(mockTitles);
    render(<BancoTitulos />);

    await waitFor(() => {
      expect(screen.getByText('Como viralizar no YouTube em 2024')).toBeInTheDocument();
    });

    const copyButtons = screen.getAllByTitle('Copiar título');
    fireEvent.click(copyButtons[0]);

    await waitFor(() => {
      expect(clipboardWriteTextMock).toHaveBeenCalledWith('Como viralizar no YouTube em 2024');
      expect(mockToast.success).toHaveBeenCalledWith('Título copiado!');
    });
  });

  it('calls export CSV and shows success', async () => {
    mockGetOutlierTitles.mockResolvedValue(mockTitles);
    mockExportOutlierTitlesToCSV.mockResolvedValue(undefined);
    window.URL.createObjectURL = jest.fn(() => 'blob:mock');
    window.URL.revokeObjectURL = jest.fn();

    render(<BancoTitulos />);

    await waitFor(() => {
      expect(screen.getByText('Filtros Avançados')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Filtros Avançados'));
    await waitFor(() => {
      expect(screen.getByText(/Exportar CSV|CSV/)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText(/Exportar CSV|CSV/));

    await waitFor(() => {
      expect(mockExportOutlierTitlesToCSV).toHaveBeenCalled();
      expect(mockToast.success).toHaveBeenCalledWith(expect.stringMatching(/CSV exportado|exported/));
    });
  });

  it('displays Short badge for short videos', async () => {
    mockGetOutlierTitles.mockResolvedValue(mockTitles);
    render(<BancoTitulos />);

    await waitFor(() => {
      expect(screen.getByText('Short')).toBeInTheDocument();
    });
  });
});
