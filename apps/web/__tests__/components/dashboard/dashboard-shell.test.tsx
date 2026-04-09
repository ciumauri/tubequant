import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { DashboardShell } from '@/components/dashboard/dashboard-shell';
import { useNavigation } from '@/components/dashboard/navigation-context';
import { useSidebar } from '@/components/dashboard/sidebar-context';
import { usePathname, useSearchParams } from 'next/navigation';
import { refreshDashboard } from '@/lib/api/dashboard';

jest.mock('next/navigation', () => ({
  usePathname: jest.fn(),
  useSearchParams: jest.fn(),
}));

// Mock dos contextos (preserve PATH_TO_PAGE so shell can resolve pathname → page)
jest.mock('@/components/dashboard/navigation-context', () => {
  const actual = jest.requireActual('@/components/dashboard/navigation-context');
  return {
    ...actual,
    NavigationProvider: ({ children }: { children: React.ReactNode }) => children,
    useNavigation: jest.fn(),
  };
});

jest.mock('@/components/dashboard/sidebar-context', () => ({
  SidebarProvider: ({ children }: { children: React.ReactNode }) => children,
  useSidebar: jest.fn(),
}));

// Mock dos componentes filhos
jest.mock('@/components/dashboard/sidebar', () => ({
  Sidebar: () => <div data-testid="sidebar">Sidebar</div>,
}));

jest.mock('@/components/dashboard/dashboard-header', () => ({
  DashboardHeader: () => <div data-testid="dashboard-header">Header</div>,
}));

jest.mock('@/components/dashboard/dashboard-header-actions', () => ({
  DashboardHeaderActions: () => <div data-testid="dashboard-header-actions">Header Actions</div>,
}));

jest.mock('@/components/dashboard/summary-cards', () => ({
  SummaryCards: ({ refreshTrigger }: { refreshTrigger: number }) => (
    <div data-testid="summary-cards" data-refresh-trigger={refreshTrigger}>
      Summary Cards
    </div>
  ),
}));

jest.mock('@/components/dashboard/outlier-table', () => ({
  OutlierTable: ({ refreshTrigger }: { refreshTrigger: number }) => (
    <div data-testid="outlier-table" data-refresh-trigger={refreshTrigger}>
      Outlier Table
    </div>
  ),
}));

jest.mock('@/components/dashboard/explorar-nichos', () => ({
  ExplorarNichos: () => <div data-testid="explorar-nichos">Explorar Nichos</div>,
}));

jest.mock('@/components/dashboard/rastreador-canais', () => ({
  RastreadorCanais: () => <div data-testid="rastreador-canais">Rastreador Canais</div>,
}));

jest.mock('@/components/dashboard/configuracoes', () => ({
  Configuracoes: () => <div data-testid="configuracoes">Configurações</div>,
}));

jest.mock('@/components/dashboard/ajuda-page', () => ({
  AjudaPage: () => <div data-testid="ajuda-page">Ajuda</div>,
}));

jest.mock('@/components/dashboard/llm-configs', () => ({
  LLMConfigs: () => <div data-testid="llm-configs">LLM Configs</div>,
}));

jest.mock('@/components/dashboard/admin-scrapers-page', () => ({
  AdminScrapersPage: () => <div data-testid="admin-scrapers">Admin Scrapers</div>,
}));

jest.mock('@/components/dashboard/admin-users-page', () => ({
  AdminUsersPage: () => <div data-testid="admin-users">Admin Users</div>,
}));

// Mock da API (mantém isApiAuthError etc. usados por hooks importados indiretamente)
jest.mock('@/lib/api/dashboard', () => ({
  ...jest.requireActual('@/lib/api/dashboard'),
  refreshDashboard: jest.fn(),
}));

// Mock do toast
jest.mock('@/lib/utils/toast', () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

// Mock do cn
jest.mock('@/lib/utils', () => ({
  cn: (...args: any[]) => args.filter(Boolean).join(' '),
}));

describe('DashboardShell', () => {
  const mockUseNavigation = useNavigation as jest.Mock;
  const mockUseSidebar = useSidebar as jest.Mock;
  const mockUsePathname = usePathname as jest.Mock;
  const mockUseSearchParams = useSearchParams as jest.Mock;
  const mockRefreshDashboard = refreshDashboard as jest.Mock;

  beforeEach(() => {
    jest.clearAllMocks();
    mockUsePathname.mockReturnValue(null);
    mockUseSearchParams.mockReturnValue(new URLSearchParams());
    mockUseNavigation.mockReturnValue({
      currentPage: 'dashboard',
      navigateTo: jest.fn(),
    });
    mockUseSidebar.mockReturnValue({
      isOpen: false,
      setIsOpen: jest.fn(),
      toggle: jest.fn(),
      collapsed: false,
      mounted: true,
      toggleMobile: jest.fn(),
    });
  });

  it('renders dashboard page correctly', () => {
    render(<DashboardShell />);
    
    expect(screen.getByTestId('sidebar')).toBeInTheDocument();
    expect(screen.getByTestId('dashboard-header')).toBeInTheDocument();
    expect(screen.getByTestId('summary-cards')).toBeInTheDocument();
    expect(screen.getByTestId('outlier-table')).toBeInTheDocument();
    expect(screen.getByText('Atualizar dados')).toBeInTheDocument();
  });

  it('renders explorar nichos page', () => {
    mockUseNavigation.mockReturnValue({
      currentPage: 'explore-niches',
      navigateTo: jest.fn(),
    });

    render(<DashboardShell />);

    expect(screen.getByTestId('explorar-nichos')).toBeInTheDocument();
    expect(screen.queryByTestId('summary-cards')).not.toBeInTheDocument();
  });

  it('renders rastreador canais page', () => {
    mockUseNavigation.mockReturnValue({
      currentPage: 'channel-tracker',
      navigateTo: jest.fn(),
    });

    render(<DashboardShell />);

    expect(screen.getByTestId('rastreador-canais')).toBeInTheDocument();
    expect(screen.queryByTestId('summary-cards')).not.toBeInTheDocument();
  });

  it('renders configuracoes page', () => {
    mockUseNavigation.mockReturnValue({
      currentPage: 'settings',
      navigateTo: jest.fn(),
    });

    render(<DashboardShell />);

    expect(screen.getByTestId('configuracoes')).toBeInTheDocument();
    expect(screen.queryByTestId('summary-cards')).not.toBeInTheDocument();
  });

  it('handles refresh button click successfully', async () => {
    const mockResponse = {
      channels_processed: 10,
      videos_updated: 25,
      outliers_set: 5,
    };
    mockRefreshDashboard.mockResolvedValue(mockResponse);

    render(<DashboardShell />);
    
    const refreshButton = screen.getByRole('button', { name: /atualizar/i });
    fireEvent.click(refreshButton);
    
    expect(refreshButton).toBeDisabled();
    
    await waitFor(() => {
      expect(mockRefreshDashboard).toHaveBeenCalled();
    });
    
    await waitFor(() => {
      expect(refreshButton).not.toBeDisabled();
    });
  });

  it('shows loading state during refresh', async () => {
    mockRefreshDashboard.mockImplementation(() => new Promise(() => {}));

    render(<DashboardShell />);
    
    const refreshButton = screen.getByRole('button', { name: /atualizar/i });
    fireEvent.click(refreshButton);
    
    expect(refreshButton).toBeDisabled();
    
    const spinner = document.querySelector('.animate-spin');
    expect(spinner).toBeInTheDocument();
  });

  it('handles refresh error', async () => {
    const errorMessage = 'Erro ao atualizar dados';
    mockRefreshDashboard.mockRejectedValue(new Error(errorMessage));

    render(<DashboardShell />);
    
    const refreshButton = screen.getByRole('button', { name: /atualizar/i });
    fireEvent.click(refreshButton);
    
    await waitFor(() => {
      expect(mockRefreshDashboard).toHaveBeenCalled();
    });
    
    await waitFor(() => {
      expect(refreshButton).not.toBeDisabled();
    });
  });

  it('passes refreshTrigger to child components', async () => {
    mockRefreshDashboard.mockResolvedValue({
      channels_processed: 10,
      videos_updated: 25,
      outliers_set: 5,
    });

    render(<DashboardShell />);
    
    // Initially refreshTrigger is 0
    expect(screen.getByTestId('summary-cards')).toHaveAttribute('data-refresh-trigger', '0');
    expect(screen.getByTestId('outlier-table')).toHaveAttribute('data-refresh-trigger', '0');
    
    const refreshButton = screen.getByRole('button', { name: /atualizar/i });
    fireEvent.click(refreshButton);
    
    await waitFor(() => {
      expect(screen.getByTestId('summary-cards')).toHaveAttribute('data-refresh-trigger', '1');
      expect(screen.getByTestId('outlier-table')).toHaveAttribute('data-refresh-trigger', '1');
    });
  });

  it('returns null for invalid page', () => {
    mockUseNavigation.mockReturnValue({
      currentPage: 'invalid-page',
      navigateTo: jest.fn(),
    });

    render(<DashboardShell />);
    
    // Should not render any page content
    expect(screen.queryByTestId('summary-cards')).not.toBeInTheDocument();
    expect(screen.queryByTestId('outlier-table')).not.toBeInTheDocument();
    expect(screen.queryByTestId('explorar-nichos')).not.toBeInTheDocument();
    expect(screen.queryByTestId('rastreador-canais')).not.toBeInTheDocument();
    expect(screen.queryByTestId('configuracoes')).not.toBeInTheDocument();
  });

  it('renders ajuda page when currentPage is help', () => {
    mockUseNavigation.mockReturnValue({
      currentPage: 'help',
      navigateTo: jest.fn(),
    });
    render(<DashboardShell />);
    expect(screen.getByTestId('ajuda-page')).toBeInTheDocument();
  });

  it('renders llm-configs page when currentPage is llm-configs', () => {
    mockUseNavigation.mockReturnValue({
      currentPage: 'llm-configs',
      navigateTo: jest.fn(),
    });
    render(<DashboardShell />);
    expect(screen.getByTestId('llm-configs')).toBeInTheDocument();
  });

  it('renders admin-scrapers page when currentPage is admin-scrapers', () => {
    mockUseNavigation.mockReturnValue({
      currentPage: 'admin-scrapers',
      navigateTo: jest.fn(),
    });
    render(<DashboardShell />);
    expect(screen.getByTestId('admin-scrapers')).toBeInTheDocument();
  });

  it('renders admin-users page when currentPage is admin-users', () => {
    mockUseNavigation.mockReturnValue({
      currentPage: 'admin-users',
      navigateTo: jest.fn(),
    });
    render(<DashboardShell />);
    expect(screen.getByTestId('admin-users')).toBeInTheDocument();
  });

  it('uses pageFromUrl when pathname matches PATH_TO_PAGE and syncs to navigation', () => {
    mockUsePathname.mockReturnValue('/dashboard/explore-niches');
    const mockNavigateTo = jest.fn();
    mockUseNavigation.mockReturnValue({
      currentPage: 'dashboard',
      navigateTo: mockNavigateTo,
    });
    render(<DashboardShell />);
    expect(screen.getByTestId('explorar-nichos')).toBeInTheDocument();
    expect(mockNavigateTo).toHaveBeenCalledWith('explore-niches');
  });
});
