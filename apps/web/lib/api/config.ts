/**
 * Configuração da API TubeQuant.
 * Em produção (Vercel) é OBRIGATÓRIO definir NEXT_PUBLIC_API_URL com a URL do backend (ex.: https://sua-api.vercel.app).
 * A variável é lida em build time — após definir no Vercel, faça um novo deploy.
 */

export function getApiBaseUrlFromEnv(
  env: NodeJS.ProcessEnv,
  win: Window | undefined
): string {
  const envUrl = (env.NEXT_PUBLIC_SERVER_URL || env.NEXT_PUBLIC_API_URL || '').trim();

  if (envUrl && envUrl.includes('backend:8001')) return 'http://localhost:8001';
  if (envUrl && envUrl.includes('backend:8000')) return 'http://localhost:8000';
  if (envUrl) return envUrl.replace(/\/$/, '');

  const isProdHost =
    typeof win !== 'undefined' &&
    win.location.hostname !== 'localhost' &&
    win.location.hostname !== '127.0.0.1';

  if (isProdHost && typeof window !== 'undefined') {
    if (process.env.NODE_ENV === 'production') {
      console.error(
        '[TubeQuant] Configure NEXT_PUBLIC_API_URL no Vercel (Settings → Environment Variables) com a URL do seu backend (ex.: https://sua-api.vercel.app). Depois faça um novo deploy.'
      );
    }
    return win.location.origin;
  }

  if (typeof win !== 'undefined') {
    return 'http://localhost:8001';
  }
  if (env.NODE_ENV === 'production') return '';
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
