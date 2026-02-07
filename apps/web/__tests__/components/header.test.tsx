import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { Header } from '@/components/header';
import { useAuth } from '@/lib/contexts/auth-context';

// Mock do next/navigation
jest.mock('next/navigation', () => ({
  useRouter: jest.fn(),
}));

// Mock do auth context
jest.mock('@/lib/contexts/auth-context', () => ({
  useAuth: jest.fn(),
}));

// Mock do toast
jest.mock('@/lib/utils/toast', () => ({
  toast: {
    success: jest.fn(),
    info: jest.fn(),
  },
}));

describe('Header', () => {
  const mockLogout = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: false,
      isAuthenticated: false,
      login: jest.fn(),
      logout: mockLogout,
      refreshUser: jest.fn(),
    });
  });

  it('renders logo and title', () => {
    render(<Header />);
    
    expect(screen.getByText('TubeQuant')).toBeInTheDocument();
    const logo = document.querySelector('svg');
    expect(logo).toBeInTheDocument();
  });

  it('shows login and register buttons when user is not authenticated', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: false,
      isAuthenticated: false,
      login: jest.fn(),
      logout: jest.fn(),
      refreshUser: jest.fn(),
    });

    render(<Header />);
    
    // Procura pelos botões dentro dos links
    expect(screen.getAllByText('Entrar')).toHaveLength(1);
    expect(screen.getByText('Cadastre-se')).toBeInTheDocument();
    expect(screen.queryByText('Dashboard')).not.toBeInTheDocument();
    expect(screen.queryByText('Sair')).not.toBeInTheDocument();
  });

  it('shows dashboard and logout buttons when user is authenticated', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: { id: '1', email: 'test@example.com', name: 'Test User' },
      isLoading: false,
      isAuthenticated: true,
      login: jest.fn(),
      logout: mockLogout,
      refreshUser: jest.fn(),
    });

    render(<Header />);
    
    expect(screen.getByText('Dashboard')).toBeInTheDocument();
    expect(screen.getByText('Sair')).toBeInTheDocument();
    expect(screen.queryAllByText('Entrar')).toHaveLength(0);
    expect(screen.queryByText('Cadastre-se')).not.toBeInTheDocument();
  });

  it('shows nothing while loading', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: true,
      isAuthenticated: false,
      login: jest.fn(),
      logout: jest.fn(),
      refreshUser: jest.fn(),
    });

    render(<Header />);
    
    expect(screen.queryAllByText('Entrar')).toHaveLength(0);
    expect(screen.queryByText('Cadastre-se')).not.toBeInTheDocument();
    expect(screen.queryByText('Dashboard')).not.toBeInTheDocument();
    expect(screen.queryByText('Sair')).not.toBeInTheDocument();
  });

  it('calls logout when logout button is clicked', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: { id: '1', email: 'test@example.com', name: 'Test User' },
      isLoading: false,
      isAuthenticated: true,
      login: jest.fn(),
      logout: mockLogout,
      refreshUser: jest.fn(),
    });

    render(<Header />);
    
    const logoutButton = screen.getByText('Sair');
    fireEvent.click(logoutButton);
    
    expect(mockLogout).toHaveBeenCalledTimes(1);
  });

  it('has correct navigation links', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: { id: '1', email: 'test@example.com', name: 'Test User' },
      isLoading: false,
      isAuthenticated: true,
      login: jest.fn(),
      logout: jest.fn(),
      refreshUser: jest.fn(),
    });

    render(<Header />);
    
    // Procura pelo link que contém o botão Dashboard
    const dashboardLink = screen.getByText('Dashboard').closest('a');
    expect(dashboardLink).toHaveAttribute('href', '/dashboard');
  });

  it('has correct styling classes', () => {
    render(<Header />);
    
    const header = document.querySelector('header');
    expect(header).toHaveClass(
      'sticky',
      'top-0',
      'z-50',
      'border-b',
      'border-border',
      'bg-surface/95',
      'backdrop-blur'
    );
  });

  it('logo links to home', () => {
    render(<Header />);
    
    const logoLink = screen.getByText('TubeQuant').closest('a');
    expect(logoLink).toHaveAttribute('href', '/');
  });
});
