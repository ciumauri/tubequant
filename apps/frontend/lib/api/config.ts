/**
 * Configuração da API TubeQuant
 */

export function getApiBaseUrlFromEnv(
  env: NodeJS.ProcessEnv,
  win: Window | undefined
): string {
  const envUrl = env.NEXT_PUBLIC_SERVER_URL || env.NEXT_PUBLIC_API_URL;

  if (envUrl && envUrl.includes('backend:8001')) return 'http://localhost:8001';
  if (envUrl && envUrl.includes('backend:8000')) return 'http://localhost:8000';
  if (envUrl) return envUrl;
  if (typeof win !== 'undefined') {
    const hostname = win.location.hostname;
    if (hostname !== 'localhost' && hostname !== '127.0.0.1') {
      return 'https://api.tubequant.example.com';
    }
    return 'http://localhost:8001';
  }
  if (env.NODE_ENV === 'production') {
    return 'https://api.tubequant.example.com';
  }
  return 'http://localhost:8001';
}

export const getApiBaseUrl = () =>
  getApiBaseUrlFromEnv(process.env, typeof window !== 'undefined' ? window : undefined);

export const API_BASE_URL = getApiBaseUrl();

export const API_ENDPOINTS = {
  auth: {
    login: '/api/auth/login',
    register: '/api/auth/register',
    me: '/api/auth/me',
  },
  health: '/health',
} as const;
