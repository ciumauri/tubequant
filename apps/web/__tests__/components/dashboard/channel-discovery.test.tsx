import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { DiscoveryProvider } from '@/contexts/DiscoveryContext';
import { LocaleProvider } from '@/lib/contexts/locale-context';
import { ChannelDiscovery } from '@/components/dashboard/channel-discovery';
import * as discoveryApi from '@/lib/api/discovery';
import * as channelsApi from '@/lib/api/channels';
import { toast } from '@/lib/utils/toast';

jest.mock('@/lib/api/discovery');
jest.mock('@/lib/api/channels');
jest.mock('@/lib/utils/toast');
jest.mock('@/lib/utils/category-auto', () => ({
  autoCategorizeChannel: jest.fn(() => 'Tecnologia'),
}));

const mockSearchChannels = discoveryApi.searchChannels as jest.MockedFunction<typeof discoveryApi.searchChannels>;
const mockGetRecommendations = discoveryApi.getRecommendations as jest.MockedFunction<typeof discoveryApi.getRecommendations>;
const mockListChannels = channelsApi.listChannels as jest.MockedFunction<typeof channelsApi.listChannels>;
const mockAddChannel = channelsApi.addChannel as jest.MockedFunction<typeof channelsApi.addChannel>;
const mockAnalyzeChannel = channelsApi.analyzeChannel as jest.MockedFunction<typeof channelsApi.analyzeChannel>;
const mockToast = toast as jest.Mocked<typeof toast>;

const mockChannelResult = {
  channel_id: 'UC123',
  title: 'Canal Teste',
  description: 'Descrição',
  thumbnail_url: 'https://thumb.jpg',
  subscriber_count: 50000,
  video_count: 100,
  avg_views_per_video: 5000,
  country: 'BR',
  published_at: '2020-01-01',
};

const wrapper = ({ children }: { children: React.ReactNode }) => (
  <LocaleProvider>
    <DiscoveryProvider>{children}</DiscoveryProvider>
  </LocaleProvider>
);

describe('ChannelDiscovery', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockListChannels.mockResolvedValue([]);
    mockSearchChannels.mockResolvedValue([]);
    mockGetRecommendations.mockResolvedValue([]);
    mockToast.success = jest.fn();
    mockToast.error = jest.fn();
    mockToast.warning = jest.fn();
    mockToast.info = jest.fn();
  });

  it('renders title and tabs', async () => {
    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(mockListChannels).toHaveBeenCalled();
    });

    expect(screen.getByText(/Buscar [Cc]anais|Search [Cc]hannels/)).toBeInTheDocument();
    expect(screen.getByText(/Em [Aa]lta|Trending/)).toBeInTheDocument();
    expect(screen.getByText(/Nichos|Niches/)).toBeInTheDocument();
  });

  it('shows search filters when search tab is active', async () => {
    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument();
    });
    expect(screen.getByText('Palavra-chave')).toBeInTheDocument();
    expect(screen.getByText('Mínimo de Inscritos')).toBeInTheDocument();
  });

  it('switches to Nichos tab and shows niche grid', async () => {
    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(mockListChannels).toHaveBeenCalled();
    });

    fireEvent.click(screen.getByText(/Nichos|Niches/));

    expect(screen.getByText(/Games|Gaming/)).toBeInTheDocument();
    expect(screen.getByText('Música')).toBeInTheDocument();
    expect(screen.getByText('Tecnologia')).toBeInTheDocument();
  });

  it('calls searchChannels when user types and clicks search', async () => {
    mockSearchChannels.mockResolvedValue([mockChannelResult]);

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
    fireEvent.change(input, { target: { value: 'tecnologia' } });
    const searchForm = input.closest('div')?.parentElement;
    const searchBtn = searchForm?.querySelector('button');
    expect(searchBtn).toBeInTheDocument();
    fireEvent.click(searchBtn!);

    await waitFor(() => {
      expect(mockSearchChannels).toHaveBeenCalledWith(
        expect.objectContaining({
          q: 'tecnologia',
          min_subscribers: 10000,
          country: 'BR',
          max_results: 50,
        })
      );
    });
  });

  it('shows results after search', async () => {
    mockSearchChannels.mockResolvedValue([mockChannelResult]);

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
    fireEvent.change(input, { target: { value: 'tech' } });
    const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
    fireEvent.click(searchBtn!);

    await waitFor(() => {
      expect(mockSearchChannels).toHaveBeenCalled();
    });

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument();
      expect(screen.getByText(/1 canais encontrados/)).toBeInTheDocument();
    });
  });

  it('calls getRecommendations when niche is clicked', async () => {
    mockGetRecommendations.mockResolvedValue([mockChannelResult]);

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(mockListChannels).toHaveBeenCalled();
    });

    fireEvent.click(screen.getByText(/Nichos|Niches/));
    fireEvent.click(screen.getByText('Tecnologia'));

    await waitFor(() => {
      expect(mockGetRecommendations).toHaveBeenCalledWith(
        expect.objectContaining({ niche: 'Tecnologia', limit: 50 })
      );
    });
  });

  it('shows error message when state.error is set', async () => {
    mockSearchChannels.mockRejectedValue(new Error('API Error'));

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
    fireEvent.change(input, { target: { value: 'test' } });
    const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
    fireEvent.click(searchBtn!);

    await waitFor(() => {
      expect(screen.getByText('API Error')).toBeInTheDocument();
      expect(screen.getByText('Erro na busca')).toBeInTheDocument();
    });
  });

  it('calls addChannel when Add to tracking is clicked', async () => {
    mockSearchChannels.mockResolvedValue([mockChannelResult]);
    mockAddChannel.mockResolvedValue({} as never);

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
    fireEvent.change(input, { target: { value: 'x' } });
    const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
    fireEvent.click(searchBtn!);

    await waitFor(() => {
      expect(screen.getByText('Canal Teste')).toBeInTheDocument();
    });

    const addButton = screen.getByRole('button', { name: /Adicionar ao [Rr]astrea(dor|mento)/i });
    fireEvent.click(addButton);

    await waitFor(() => {
      expect(mockAddChannel).toHaveBeenCalledWith('UC123', 'Tecnologia');
      expect(mockToast.success).toHaveBeenCalled();
    });
  });

  it('switches to Em Alta tab', async () => {
    mockGetRecommendations.mockResolvedValue([mockChannelResult]);

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => expect(mockListChannels).toHaveBeenCalled());

    fireEvent.click(screen.getByText(/Em [Aa]lta|Trending/));

    await waitFor(() => {
      expect(screen.getByText(/Em [Aa]lta|Trending/)).toBeInTheDocument();
    });
  });

  it('handles listChannels error on load', async () => {
    const errSpy = jest.spyOn(console, 'error').mockImplementation(() => {});
    mockListChannels.mockRejectedValueOnce(new Error('Network error'));

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => expect(mockListChannels).toHaveBeenCalled());

    expect(screen.getByText(/Buscar [Cc]anais|Search [Cc]hannels/)).toBeInTheDocument();
    errSpy.mockRestore();
  });

  it('shows quota message when search returns empty array', async () => {
    mockSearchChannels.mockResolvedValue([]);

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());

    const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
    fireEvent.change(input, { target: { value: 'tech' } });
    const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
    fireEvent.click(searchBtn!);

    await waitFor(() => {
      expect(mockSearchChannels).toHaveBeenCalled();
    });
    await waitFor(() => {
      expect(screen.getByText(/Limite diário da API do YouTube atingido/i)).toBeInTheDocument();
    });
  });

  it('uses cache on second search with same query and does not call searchChannels again', async () => {
    mockSearchChannels.mockResolvedValue([mockChannelResult]);

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());

    const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
    fireEvent.change(input, { target: { value: 'cache-test' } });
    const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
    fireEvent.click(searchBtn!);

    await waitFor(() => {
      expect(mockSearchChannels).toHaveBeenCalledTimes(1);
      expect(screen.getByText('Canal Teste')).toBeInTheDocument();
    });

    fireEvent.click(searchBtn!);

    await waitFor(() => {
      expect(mockSearchChannels).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByText('Canal Teste')).toBeInTheDocument();
  });
});
