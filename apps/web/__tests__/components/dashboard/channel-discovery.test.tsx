import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import * as authContext from '@/lib/contexts/auth-context';
import { LocaleProvider } from '@/lib/contexts/locale-context';
import { ChannelDiscovery } from '@/components/dashboard/channel-discovery';
import * as discoveryApi from '@/lib/api/discovery';
import * as starterApi from '@/lib/api/starter';
import { toast } from '@/lib/utils/toast';

const mockUseAuth = jest.fn();
jest.mock('@/lib/contexts/auth-context', () => {
  const actual = jest.requireActual<typeof import('@/lib/contexts/auth-context')>(
    '@/lib/contexts/auth-context',
  );
  return {
    ...actual,
    useAuth: () => mockUseAuth(),
  };
});

jest.mock('next/navigation', () => ({
  usePathname: () => '/dashboard/channel-discovery',
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
}));
jest.mock('@/lib/api/discovery');
jest.mock('@/lib/api/starter');
jest.mock('@/lib/utils/toast');

const mockGetDiscoveryTopOutliers = discoveryApi.getDiscoveryTopOutliers as jest.MockedFunction<
  typeof discoveryApi.getDiscoveryTopOutliers
>;
const mockGetDiscoveryIndexCountryCounts =
  discoveryApi.getDiscoveryIndexCountryCounts as jest.MockedFunction<
    typeof discoveryApi.getDiscoveryIndexCountryCounts
  >;
const mockGetNiches = starterApi.getNiches as jest.MockedFunction<typeof starterApi.getNiches>;
const mockGetSubnichesByNicheId = starterApi.getSubnichesByNicheId as jest.MockedFunction<
  typeof starterApi.getSubnichesByNicheId
>;
const mockListLaunches = starterApi.listLaunches as jest.MockedFunction<typeof starterApi.listLaunches>;
const mockGetOutlierFavorites = starterApi.getOutlierFavorites as jest.MockedFunction<
  typeof starterApi.getOutlierFavorites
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

describe('ChannelDiscovery (outliers only)', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockUseAuth.mockReturnValue(defaultAuth);
    mockGetDiscoveryTopOutliers.mockResolvedValue({
      items: [
        {
          video_id: 'vid1',
          title: 'Vídeo Outlier Teste',
          thumbnail: 'https://example.com/t.jpg',
          channel_id: 'UC1',
          channel: 'Canal Teste',
          stats: { views: 100000, z_score: 2.5, performance_multiplier: 12, is_explosive: false },
          channel_baseline: { mean_view_count: 50000, std_view_count: 10000, sample_n: 3 },
        },
      ],
      meta: { min_z_score: 0, days_ago: 180, count: 1, offset: 0, limit: 50, has_more: false },
    });
    mockGetDiscoveryIndexCountryCounts.mockResolvedValue({
      total_indexed: 100,
      by_country: { BR: 50 },
    });
    mockGetNiches.mockResolvedValue({
      niches: [{ id: 1, name: 'Tecnologia', score: 100, category: 'Tech' }],
      total: 1,
    });
    mockGetSubnichesByNicheId.mockResolvedValue({ subniches: [], total: 0 });
    mockListLaunches.mockResolvedValue({
      launches: [{ id: 'launch-1', is_active: true, name: 'Test' } as starterApi.LaunchListItem],
    });
    mockGetOutlierFavorites.mockResolvedValue([]);
    mockToast.success = jest.fn();
    mockToast.error = jest.fn();
    mockToast.warning = jest.fn();
    mockToast.info = jest.fn();
  });

  it('carrega feed de outliers ao montar (sem abas de busca)', async () => {
    render(<ChannelDiscovery />, { wrapper });

    await waitFor(
      () => {
        expect(mockGetDiscoveryTopOutliers).toHaveBeenCalledWith(
          expect.objectContaining({
            sort_by: 'z_score',
          }),
        );
        expect(mockGetDiscoveryTopOutliers).toHaveBeenCalledWith(
          expect.not.objectContaining({
            subscribers_min: expect.anything(),
            min_z_score: expect.anything(),
          }),
        );
        expect(screen.getByText('Vídeo Outlier Teste')).toBeInTheDocument();
      },
      { timeout: 4000 },
    );

    expect(screen.queryByText(/Buscar [Cc]anais|Search [Cc]hannels/)).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Nichos$|^Niches$/i })).not.toBeInTheDocument();
  });

  it('mostra intro curada e botão de filtros', async () => {
    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => expect(mockGetDiscoveryTopOutliers).toHaveBeenCalled());

    expect(screen.getByRole('button', { name: /Filtros e busca|Filters & search/i })).toBeInTheDocument();
    expect(
      screen.getByText(/melhor desempenho|top-performing|mejor rendimiento/i),
    ).toBeInTheDocument();
  });

  it('mostra erro quando top-outliers falha', async () => {
    const detail = 'Não foi possível carregar os vídeos. Tente novamente em instantes.';
    mockGetDiscoveryTopOutliers.mockRejectedValueOnce(new Error(detail));

    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => {
      expect(screen.getByText(detail)).toBeInTheDocument();
    });
  });

  it('recarrega lista ao clicar no botão', async () => {
    render(<ChannelDiscovery />, { wrapper });

    await waitFor(() => expect(mockGetDiscoveryTopOutliers).toHaveBeenCalledTimes(1));

    const reloadBtn = screen.getByRole('button', { name: /Recarregar lista|Reload list/i });
    fireEvent.click(reloadBtn);

    await waitFor(() => expect(mockGetDiscoveryTopOutliers).toHaveBeenCalledTimes(2));
  });
});
