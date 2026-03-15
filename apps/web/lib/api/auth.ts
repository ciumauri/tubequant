/**
 * API de autenticação — mesmo padrão do photo-events-platform
 */
import { API_JSON_HEADERS, getApiBaseUrl, logApiConnectionError } from './config';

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
  const url = `${getApiBaseUrl()}/api/auth/login`;
  let response: Response;
  try {
    response = await fetch(url, {
      method: 'POST',
      headers: API_JSON_HEADERS,
      body: JSON.stringify(data),
    });
  } catch (err) {
    logApiConnectionError(err, getApiBaseUrl());
    throw err;
  }

  if (!response.ok) {
    let errorMessage = 'Email ou senha incorretos';
    try {
      const error = await response.json();
      errorMessage = error.detail || error.message || errorMessage;
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  const authData = await response.json();

  if (typeof window !== 'undefined') {
    localStorage.setItem(TOKEN_KEY, authData.access_token);
    if (authData.refresh_token) localStorage.setItem('refresh_token', authData.refresh_token);
    localStorage.setItem(USER_KEY, JSON.stringify(authData.user));
  }

  return authData;
}

export async function register(data: RegisterData): Promise<{ id: string; email: string }> {
  const url = `${getApiBaseUrl()}/api/auth/register`;
  let response: Response;
  try {
    response = await fetch(url, {
      method: 'POST',
      headers: API_JSON_HEADERS,
      body: JSON.stringify(data),
    });
  } catch (err) {
    logApiConnectionError(err, getApiBaseUrl());
    throw err;
  }

  if (!response.ok) {
    let errorMessage = 'Erro ao registrar usuário';
    try {
      const error = await response.json();
      errorMessage = error.detail || error.message || errorMessage;
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}

export async function getCurrentUser(): Promise<{
  id: string;
  email: string;
  role: string;
  subscription_plan?: string;
  trial_ends_at?: string | null;
} | null> {
  const token = getStoredToken();
  if (!token) return null;

  const response = await fetch(`${getApiBaseUrl()}/api/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) return null;
  return response.json();
}

export function logout(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  localStorage.removeItem('refresh_token');
}

export interface ChangePasswordData {
  current_password: string;
  new_password: string;
}

export async function changePassword(data: ChangePasswordData): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para alterar a senha');

  const response = await fetch(`${getApiBaseUrl()}/api/auth/me/password`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      current_password: data.current_password,
      new_password: data.new_password,
    }),
  });

  if (!response.ok) {
    let errorMessage = 'Não foi possível alterar a senha';
    try {
      const error = await response.json();
      errorMessage = typeof error.detail === 'string' ? error.detail : errorMessage;
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }
}

export async function exportUserData(): Promise<Record<string, unknown>> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para exportar dados');

  const response = await fetch(`${getApiBaseUrl()}/api/auth/me/export`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    let errorMessage = 'Não foi possível exportar os dados';
    try {
      const error = await response.json();
      errorMessage = typeof error.detail === 'string' ? error.detail : errorMessage;
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}

export interface DeleteAccountData {
  password?: string;
  confirm: boolean;
}

export async function deleteAccount(data: DeleteAccountData): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Faça login para excluir a conta');

  const response = await fetch(`${getApiBaseUrl()}/api/auth/me`, {
    method: 'DELETE',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    let errorMessage = 'Não foi possível excluir a conta';
    try {
      const error = await response.json();
      errorMessage = typeof error.detail === 'string' ? error.detail : errorMessage;
    } catch {
      errorMessage = `Erro ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorMessage);
  }
}

export async function getGoogleAuthorizationUrl(): Promise<string> {
  const response = await fetch(`${getApiBaseUrl()}/api/auth/google/authorization-url`);
  if (!response.ok) throw new Error('Não foi possível obter a URL de autorização do Google');
  const data = await response.json();
  if (!data.authorization_url) throw new Error('URL de autorização não retornada');
  return data.authorization_url;
}
