import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import LoginPage from '@/app/login/page';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/contexts/auth-context';
import { getGoogleAuthorizationUrl } from '@/lib/api/auth';

// Mock do next/navigation
jest.mock('next/navigation', () => ({
  useRouter: jest.fn(),
}));

// Mock do auth context
jest.mock('@/lib/contexts/auth-context', () => ({
  useAuth: jest.fn(),
}));

// Mock da API
jest.mock('@/lib/api/auth', () => ({
  getGoogleAuthorizationUrl: jest.fn(),
}));

// Mock do toast
jest.mock('@/lib/utils/toast', () => ({
  toast: {
    error: jest.fn(),
  },
}));

// Mock do Header
jest.mock('@/components/header', () => ({
  Header: () => <div data-testid="header">Header</div>,
}));

describe('LoginPage', () => {
  const mockPush = jest.fn();
  const mockLogin = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
    (useRouter as jest.Mock).mockReturnValue({
      push: mockPush,
    });
    (useAuth as jest.Mock).mockReturnValue({
      login: mockLogin,
      isAuthenticated: false,
      isLoading: false,
    });
  });

  it('renders login form correctly', () => {
    render(<LoginPage />);
    
    expect(screen.getAllByText('Entrar')).toHaveLength(2); // Título e botão
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
    expect(screen.getByLabelText('Senha')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Entrar' })).toBeInTheDocument();
    expect(screen.getByText('Entrar com Google')).toBeInTheDocument();
  });

  it('redirects authenticated users to my-launches', () => {
    (useAuth as jest.Mock).mockReturnValue({
      login: jest.fn(),
      isAuthenticated: true,
      isLoading: false,
    });

    render(<LoginPage />);
    
    expect(mockPush).toHaveBeenCalledWith('/dashboard/my-launches');
  });

  it('updates input values correctly', () => {
    render(<LoginPage />);
    
    const emailInput = screen.getByLabelText('Email');
    const passwordInput = screen.getByLabelText('Senha');
    
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    
    expect(emailInput).toHaveValue('test@example.com');
    expect(passwordInput).toHaveValue('password123');
  });

  it('submits form with correct credentials', async () => {
    mockLogin.mockResolvedValue(undefined);
    
    render(<LoginPage />);
    
    const emailInput = screen.getByLabelText('Email');
    const passwordInput = screen.getByLabelText('Senha');
    const submitButton = screen.getByRole('button', { name: 'Entrar' });
    
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith({
        email: 'test@example.com',
        password: 'password123',
      });
    });
  });

  it('shows error message when login fails', async () => {
    const errorMessage = 'Credenciais inválidas';
    mockLogin.mockRejectedValue(new Error(errorMessage));
    
    render(<LoginPage />);
    
    const emailInput = screen.getByLabelText('Email');
    const passwordInput = screen.getByLabelText('Senha');
    const submitButton = screen.getByRole('button', { name: 'Entrar' });
    
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });
    fireEvent.change(passwordInput, { target: { value: 'wrongpassword' } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(errorMessage)).toBeInTheDocument();
    });
  });

  it('handles non-Error objects in login error', async () => {
    mockLogin.mockRejectedValue('String error');
    
    render(<LoginPage />);
    
    const emailInput = screen.getByLabelText('Email');
    const passwordInput = screen.getByLabelText('Senha');
    const submitButton = screen.getByRole('button', { name: 'Entrar' });
    
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Erro ao fazer login/)).toBeInTheDocument();
    });
  });

  it('shows loading state during submission', async () => {
    mockLogin.mockImplementation(() => new Promise(() => {}));
    
    render(<LoginPage />);
    
    const emailInput = screen.getByLabelText('Email');
    const passwordInput = screen.getByLabelText('Senha');
    const submitButton = screen.getByRole('button', { name: 'Entrar' });
    
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    fireEvent.click(submitButton);
    
    // Verifica se o ícone de loading aparece
    const loader = document.querySelector('.animate-spin');
    expect(loader).toBeInTheDocument();
    expect(submitButton).toBeDisabled();
  });

  it('handles Google login correctly', async () => {
    const googleUrl = 'https://accounts.google.com/oauth/authorize?...';
    (getGoogleAuthorizationUrl as jest.Mock).mockResolvedValue(googleUrl);
    
    // Mock window.location.href
    delete (window as any).location;
    window.location.href = '';
    
    render(<LoginPage />);
    
    const googleButton = screen.getByRole('button', { name: 'Entrar com Google' });
    fireEvent.click(googleButton);
    
    await waitFor(() => {
      expect(getGoogleAuthorizationUrl).toHaveBeenCalled();
    });
  });

  it('shows error when Google login fails', async () => {
    const errorMessage = 'Erro ao iniciar login com Google';
    (getGoogleAuthorizationUrl as jest.Mock).mockRejectedValue(new Error(errorMessage));
    
    render(<LoginPage />);
    
    const googleButton = screen.getByRole('button', { name: 'Entrar com Google' });
    fireEvent.click(googleButton);
    
    await waitFor(() => {
      expect(screen.getByText(errorMessage)).toBeInTheDocument();
    });
  });

  it('handles non-Error objects in Google login error', async () => {
    (getGoogleAuthorizationUrl as jest.Mock).mockRejectedValue('Google error string');
    
    render(<LoginPage />);
    
    const googleButton = screen.getByRole('button', { name: 'Entrar com Google' });
    fireEvent.click(googleButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Erro ao .*login com Google/)).toBeInTheDocument();
    });
  });

  it('disables submit button during loading', async () => {
    mockLogin.mockImplementation(() => new Promise(() => {}));
    
    render(<LoginPage />);
    
    const emailInput = screen.getByLabelText('Email');
    const passwordInput = screen.getByLabelText('Senha');
    const submitButton = screen.getByRole('button', { name: 'Entrar' });
    
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    fireEvent.click(submitButton);
    
    // Apenas o botão de submit é desabilitado, não os inputs
    expect(submitButton).toBeDisabled();
    expect(emailInput).not.toBeDisabled();
    expect(passwordInput).not.toBeDisabled();
  });
});
