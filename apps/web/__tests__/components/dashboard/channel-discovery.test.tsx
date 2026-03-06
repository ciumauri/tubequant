import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import * as authContext from '@/lib/contexts/auth-context';
import { DiscoveryProvider } from '@/contexts/DiscoveryContext';
import { LocaleProvider } from '@/lib/contexts/locale-context';
import { ChannelDiscovery } from '@/components/dashboard/channel-discovery';
import * as discoveryApi from '@/lib/api/discovery';
import * as channelsApi from '@/lib/api/channels';
import * as starterApi from '@/lib/api/starter';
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
  usePathname: () => '/dashboard',
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
}));
jest.mock('@/lib/api/discovery');
jest.mock('@/lib/api/channels');
jest.mock('@/lib/api/starter');
jest.mock('@/lib/utils/toast');
jest.mock('@/lib/utils/category-auto', () => ({
  autoCategorizeChannel: jest.fn(() => 'Tecnologia'),
}));

const mockSearchChannels = discoveryApi.searchChannels as jest.MockedFunction<typeof discoveryApi.searchChannels>;
const mockGetRecommendations = discoveryApi.getRecommendations as jest.MockedFunction<typeof discoveryApi.getRecommendations>;
const mockListChannels = channelsApi.listChannels as jest.MockedFunction<typeof channelsApi.listChannels>;
const mockAddChannel = channelsApi.addChannel as jest.MockedFunction<typeof channelsApi.addChannel>;
const mockAnalyzeChannel = channelsApi.analyzeChannel as jest.MockedFunction<typeof channelsApi.analyzeChannel>;
const mockModelChannel = channelsApi.modelChannel as jest.MockedFunction<typeof channelsApi.modelChannel>;
const mockModelChannelStrategy = channelsApi.modelChannelStrategy as jest.MockedFunction<typeof channelsApi.modelChannelStrategy>;
const mockGetNiches = starterApi.getNiches as jest.MockedFunction<typeof starterApi.getNiches>;
const mockGetSubnichesByNicheId = starterApi.getSubnichesByNicheId as jest.MockedFunction<typeof starterApi.getSubnichesByNicheId>;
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
    <LocaleProvider>
      <DiscoveryProvider>{children}</DiscoveryProvider>
    </LocaleProvider>
  </authContext.AuthProvider>
);

describe('ChannelDiscovery', () => {
  const mockNichesFromApi = [
    { id: 1, name: 'Tecnologia', score: 100, category: 'Tech' },
    { id: 2, name: 'Música', score: 90, category: 'Arts' },
    { id: 3, name: 'Games', score: 80, category: 'Gaming' },
  ];

  beforeEach(() => {
    jest.clearAllMocks();
    mockUseAuth.mockReturnValue(defaultAuth);
    mockListChannels.mockResolvedValue([]);
    mockSearchChannels.mockResolvedValue([]);
    mockGetRecommendations.mockResolvedValue([]);
    mockGetNiches.mockResolvedValue({ niches: mockNichesFromApi, total: mockNichesFromApi.length });
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [], total: 0 });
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
    expect(screen.getByText(/Nichos|Niches/)).toBeInTheDocument();
    expect(screen.getByText(/Modelar Canal/)).toBeInTheDocument();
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

    await waitFor(() => {
      expect(mockGetNiches).toHaveBeenCalled();
    });
    await waitFor(() => {
      expect(screen.getByText('Tecnologia')).toBeInTheDocument();
      expect(screen.getByText('Música')).toBeInTheDocument();
      expect(screen.getByText('Games')).toBeInTheDocument();
    });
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
    await waitFor(() => {
      expect(screen.getByText('Tecnologia')).toBeInTheDocument();
    });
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

  it('switches to Modelar Canal tab', async () => {
    mockGetRecommendations.mockResolvedValue([mockChannelResult]);

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => expect(mockListChannels).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: /Modelar Canal/ }));

    await waitFor(() => {
      // Tab content: upgrade CTA (when no plan) or form with URL label
      expect(
        screen.getByText(/Fazer upgrade para desbloquear|URL ou ID do canal/)
      ).toBeInTheDocument();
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

  it('uses cache when clicking same niche twice in Nichos tab', async () => {
    mockGetRecommendations.mockResolvedValue([mockChannelResult]);
    render(<ChannelDiscovery />, { wrapper });
    await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
    fireEvent.click(screen.getByText(/Nichos|Niches/));
    await waitFor(() => expect(screen.getByText('Tecnologia')).toBeInTheDocument());
    fireEvent.click(screen.getByText('Tecnologia'));
    await waitFor(() => expect(mockGetRecommendations).toHaveBeenCalledWith(expect.objectContaining({ niche: 'Tecnologia', limit: 50 })));
    const firstCallCount = mockGetRecommendations.mock.calls.length;
    fireEvent.click(screen.getByText('Tecnologia'));
    await waitFor(() => {
      expect(mockGetRecommendations.mock.calls.length).toBe(firstCallCount);
    });
  });

  it('shows info toast when Add to tracking is clicked and channel already exists', async () => {
    mockSearchChannels.mockResolvedValue([mockChannelResult]);
    mockAddChannel.mockRejectedValue(new Error('Channel already exists'));

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
    const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
    fireEvent.change(input, { target: { value: 'x' } });
    fireEvent.click(input.closest('div')?.parentElement?.querySelector('button')!);
    await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Adicionar ao [Rr]astrea(dor|mento)/i }));

    await waitFor(() => {
      expect(mockAddChannel).toHaveBeenCalled();
      expect(mockToast.info).toHaveBeenCalled();
      const infoCall = mockToast.info.mock.calls[0];
      expect(infoCall[0]).toMatch(/já está sendo rastreado|já está no rastreamento/i);
    });
  });

  it('shows quota message when getRecommendations returns empty in Nichos tab', async () => {
    mockGetRecommendations.mockResolvedValue([]);
    render(<ChannelDiscovery />, { wrapper });
    await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
    fireEvent.click(screen.getByText(/Nichos|Niches/));
    await waitFor(() => expect(screen.getByText('Tecnologia')).toBeInTheDocument());
    fireEvent.click(screen.getByText('Tecnologia'));
    await waitFor(
      () => {
        expect(screen.getByText(/Limite diário da API do YouTube atingido/i)).toBeInTheDocument();
      },
      { timeout: 3000 }
    );
  });

  it('calls analyzeChannel when Analisar Canal is clicked on a result', async () => {
    mockSearchChannels.mockResolvedValue([mockChannelResult]);
    mockAddChannel.mockResolvedValue({} as never);
    mockAnalyzeChannel.mockResolvedValue({
      channel: {
        title: 'Canal Teste',
        sub_count: 50000,
        view_count: 1000000,
        video_count: 100,
        views_gained_7d: null,
        subscribers_gained_7d: null,
        estimated_earnings_min_usd: null,
        estimated_earnings_max_usd: null,
      },
      message: '',
    });
    render(<ChannelDiscovery />, { wrapper });
    await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
    const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
    fireEvent.change(input, { target: { value: 'tech' } });
    const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
    fireEvent.click(searchBtn!);
    await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
    const analyzeBtn = screen.getByRole('button', { name: /Analisar Canal/i });
    fireEvent.click(analyzeBtn);
    await waitFor(() => {
      expect(mockAddChannel).toHaveBeenCalled();
      expect(mockAnalyzeChannel).toHaveBeenCalledWith('UC123');
    });
  });

  describe('analyze channel error branches', () => {
    it('shows toast when canal não encontrado', async () => {
      mockSearchChannels.mockResolvedValue([mockChannelResult]);
      mockAddChannel.mockResolvedValue({} as never);
      mockAnalyzeChannel.mockRejectedValue(new Error('Canal não encontrado'));
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
      const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
      fireEvent.change(input, { target: { value: 'tech' } });
      const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
      fireEvent.click(searchBtn!);
      await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Analisar Canal/i }));
      await waitFor(() => {
        expect(mockToast.error).toHaveBeenCalledWith(expect.stringContaining('não encontrado'));
      });
    });

    it('shows need-login toast when error contains Faça login', async () => {
      mockSearchChannels.mockResolvedValue([mockChannelResult]);
      mockAddChannel.mockResolvedValue({} as never);
      mockAnalyzeChannel.mockRejectedValue(new Error('Faça login para continuar'));
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
      const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
      fireEvent.change(input, { target: { value: 'tech' } });
      const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
      fireEvent.click(searchBtn!);
      await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Analisar Canal/i }));
      await waitFor(() => expect(mockToast.error).toHaveBeenCalled());
    });

    it('shows quota warning when error contains quota', async () => {
      mockSearchChannels.mockResolvedValue([mockChannelResult]);
      mockAddChannel.mockResolvedValue({} as never);
      mockAnalyzeChannel.mockRejectedValue(new Error('quota exceeded'));
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
      const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
      fireEvent.change(input, { target: { value: 'tech' } });
      const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
      fireEvent.click(searchBtn!);
      await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Analisar Canal/i }));
      await waitFor(() => {
        expect(mockToast.warning).toHaveBeenCalledWith(expect.stringContaining('Limite diário'));
      });
    });

    it('shows connect Google info when error contains conecte sua conta Google', async () => {
      mockSearchChannels.mockResolvedValue([mockChannelResult]);
      mockAddChannel.mockResolvedValue({} as never);
      mockAnalyzeChannel.mockRejectedValue(new Error('conecte sua conta Google'));
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
      const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
      fireEvent.change(input, { target: { value: 'tech' } });
      const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
      fireEvent.click(searchBtn!);
      await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Analisar Canal/i }));
      await waitFor(() => expect(mockToast.info).toHaveBeenCalled());
    });

    it('shows API not configured error when message contains API key', async () => {
      mockSearchChannels.mockResolvedValue([mockChannelResult]);
      mockAddChannel.mockResolvedValue({} as never);
      mockAnalyzeChannel.mockRejectedValue(new Error('API key não configurada'));
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
      const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
      fireEvent.change(input, { target: { value: 'tech' } });
      const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
      fireEvent.click(searchBtn!);
      await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Analisar Canal/i }));
      await waitFor(() => {
        expect(mockToast.error).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({ description: expect.any(String) }));
      });
    });
  });

  describe('add to tracking error branches', () => {
    it('shows quota warning when addChannel rejects with quota', async () => {
      mockSearchChannels.mockResolvedValue([mockChannelResult]);
      mockAddChannel.mockRejectedValue(new Error('quota exceeded'));
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
      const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
      fireEvent.change(input, { target: { value: 'tech' } });
      const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
      fireEvent.click(searchBtn!);
      await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Adicionar ao rastreador/i }));
      await waitFor(() => expect(mockToast.warning).toHaveBeenCalled());
    });

    it('shows error toast when addChannel rejects with Faça login', async () => {
      mockSearchChannels.mockResolvedValue([mockChannelResult]);
      mockAddChannel.mockRejectedValue(new Error('Faça login'));
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
      const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
      fireEvent.change(input, { target: { value: 'tech' } });
      const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
      fireEvent.click(searchBtn!);
      await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Adicionar ao rastreador/i }));
      await waitFor(() => expect(mockToast.error).toHaveBeenCalled());
    });

    it('shows API error when addChannel rejects with API key', async () => {
      mockSearchChannels.mockResolvedValue([mockChannelResult]);
      mockAddChannel.mockRejectedValue(new Error('API key não configurada'));
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...')).toBeInTheDocument());
      const input = screen.getByPlaceholderText('Ex: tecnologia, gaming, culinária...');
      fireEvent.change(input, { target: { value: 'tech' } });
      const searchBtn = input.closest('div')?.parentElement?.querySelector('button');
      fireEvent.click(searchBtn!);
      await waitFor(() => expect(screen.getByText('Canal Teste')).toBeInTheDocument());
      fireEvent.click(screen.getByRole('button', { name: /Adicionar ao rastreador/i }));
      await waitFor(() => {
        expect(mockToast.error).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({ description: expect.any(String) }));
      });
    });
  });

  describe('Modelar Canal tab (creator plan)', () => {
    beforeEach(() => {
      mockUseAuth.mockReturnValue({
        ...defaultAuth,
        user: { id: '1', email: 'a@b.com', role: 'user', subscription_plan: 'creator' },
        isAuthenticated: true,
      });
    });

    it('shows URL input and Gerar Raio-X button', async () => {
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
      fireEvent.click(screen.getByText(/Modelar Canal/));
      await waitFor(() => {
        expect(screen.getByPlaceholderText(/youtube\.com\/@canal/)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Gerar Raio-X' })).toBeInTheDocument();
      });
    });

    it('shows toast when Gerar Raio-X clicked with empty URL', async () => {
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
      fireEvent.click(screen.getByText(/Modelar Canal/));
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
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
      fireEvent.click(screen.getByText(/Modelar Canal/));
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
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
      fireEvent.click(screen.getByText(/Modelar Canal/));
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
      render(<ChannelDiscovery />, { wrapper });
      await waitFor(() => expect(mockListChannels).toHaveBeenCalled());
      fireEvent.click(screen.getByText(/Modelar Canal/));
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
