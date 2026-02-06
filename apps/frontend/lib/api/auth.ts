import { API_BASE_URL, getApiBaseUrl, API_ENDPOINTS } from './config';

export interface LoginData {
  email: string;
  password: string;
}

export interface RegisterData {
  email: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  refresh_token?: string;
  token_type: string;
  user: { id: string; email: string; role: string };
}

const TOKEN_KEY = 'access_token';
const USER_KEY = 'user';

export function getStoredToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): { id: string; email: string; role: string } | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function isAuthenticated(): boolean {
  return !!getStoredToken();
}

export async function login(data: LoginData): Promise<AuthResponse> {
  const res = await fetch(`${API_BASE_URL}${API_ENDPOINTS.auth.login}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Email ou senha incorretos');
  }
  return res.json();
}

export async function register(data: RegisterData): Promise<{ id: string; email: string }> {
  const res = await fetch(`${API_BASE_URL}/api/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Erro ao registrar');
  }
  return res.json();
}

export async function getCurrentUser(): Promise<{
  id: string;
  email: string;
  role: string;
} | null> {
  const token = getStoredToken();
  if (!token) return null;
  const res = await fetch(`${API_BASE_URL}${API_ENDPOINTS.auth.me}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) return null;
  return res.json();
}

export function logout(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  const REFRESH_KEY = 'refresh_token';
  localStorage.removeItem(REFRESH_KEY);
}

/**
 * Retorna a URL de autorização do Google para login (redirecionar o usuário).
 */
export async function getGoogleAuthorizationUrl(): Promise<string> {
  const res = await fetch(`${getApiBaseUrl()}/api/auth/google/authorization-url`);
  if (!res.ok) throw new Error('Não foi possível obter a URL de autorização do Google');
  const data = await res.json();
  if (!data.authorization_url) throw new Error('URL de autorização não retornada');
  return data.authorization_url;
}
