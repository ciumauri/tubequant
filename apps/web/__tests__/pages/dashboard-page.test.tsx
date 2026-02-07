import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import DashboardPage from '@/app/dashboard/page';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/contexts/auth-context';

// Mock do next/navigation
jest.mock('next/navigation', () => ({
  useRouter: jest.fn(),
}));

// Mock do auth context
jest.mock('@/lib/contexts/auth-context', () => ({
  useAuth: jest.fn(),
}));

// Mock do DashboardShell
jest.mock('@/components/dashboard/dashboard-shell', () => ({
  DashboardShell: () => <div data-testid="dashboard-shell">Dashboard Content</div>,
}));

describe('DashboardPage', () => {
  const mockReplace = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
    (useRouter as jest.Mock).mockReturnValue({
      replace: mockReplace,
    });
  });

  it('shows loading spinner while auth is loading', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: true,
    });

    render(<DashboardPage />);

    const spinner = document.querySelector('.animate-spin');
    expect(spinner).toBeInTheDocument();
    expect(spinner).toHaveClass('rounded-full', 'border-2', 'border-brand', 'border-t-transparent');
  });

  it('redirects to login when user is not authenticated', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: false,
    });

    render(<DashboardPage />);

    expect(mockReplace).toHaveBeenCalledWith('/login');
  });

  it('renders dashboard shell when user is authenticated', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: { id: '1', email: 'test@example.com', name: 'Test User' },
      isLoading: false,
    });

    render(<DashboardPage />);

    expect(screen.getByTestId('dashboard-shell')).toBeInTheDocument();
    expect(screen.getByText('Dashboard Content')).toBeInTheDocument();
  });

  it('does not redirect while loading', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: true,
    });

    render(<DashboardPage />);

    expect(mockReplace).not.toHaveBeenCalled();
  });

  it('returns null when user is not authenticated and not loading', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: false,
    });

    const { container } = render(<DashboardPage />);

    // After redirect, component should return null
    expect(container.firstChild).toBeNull();
  });

  it('has correct loading container styling', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: true,
    });

    render(<DashboardPage />);

    const container = document.querySelector('.flex.min-h-screen');
    expect(container).toHaveClass('flex', 'min-h-screen', 'items-center', 'justify-center', 'bg-surface');
  });
});
