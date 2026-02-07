import { render } from '@testing-library/react';
import '@testing-library/jest-dom';
import HomePage from '@/app/page';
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

describe('HomePage', () => {
  const mockReplace = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
    (useRouter as jest.Mock).mockReturnValue({
      replace: mockReplace,
    });
  });

  it('redirects to dashboard when user is authenticated', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: { id: '1', email: 'test@example.com' },
      isLoading: false,
    });

    render(<HomePage />);

    expect(mockReplace).toHaveBeenCalledWith('/dashboard');
  });

  it('redirects to login when user is not authenticated', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: false,
    });

    render(<HomePage />);

    expect(mockReplace).toHaveBeenCalledWith('/login');
  });

  it('does not redirect while loading', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: true,
    });

    render(<HomePage />);

    expect(mockReplace).not.toHaveBeenCalled();
  });

  it('returns null (renders nothing)', () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: null,
      isLoading: true,
    });

    const { container } = render(<HomePage />);

    expect(container.firstChild).toBeNull();
  });
});
