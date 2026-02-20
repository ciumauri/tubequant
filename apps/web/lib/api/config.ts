const LOG_PREFIX = '[TubeQuant API]';

/**
 * Configuração da API TubeQuant.
 * Base URL: no browser prioriza window.__TUBEQUANT_API_URL__ (injetado pelo layout em runtime na Vercel),
 * depois NEXT_PUBLIC_API_URL / NEXT_PUBLIC_SERVER_URL. Em produção, rewrites /api/* encaminham ao backend.
 */

declare global {
  interface Window {
    __TUBEQUANT_API_URL__?: string;
  }
}

export function getApiBaseUrlFromEnv(
  env: NodeJS.ProcessEnv,
  win: Window | undefined
): string {
  // No browser: prioridade para o valor injetado pelo servidor (layout), que enxerga a env em runtime na Vercel
  if (typeof win !== 'undefined' && win.__TUBEQUANT_API_URL__) {
    const injected = win.__TUBEQUANT_API_URL__.trim().replace(/\/$/, '');
    if (injected) return injected;
  }

  const envUrl = (env.NEXT_PUBLIC_API_URL || env.NEXT_PUBLIC_SERVER_URL || '').trim();

  if (envUrl && envUrl.includes('backend:8001')) return 'http://localhost:8001';
  if (envUrl && envUrl.includes('backend:8000')) return 'http://localhost:8000';
  if (envUrl) return envUrl.replace(/\/$/, '');

  if (typeof win !== 'undefined') {
    const hostname = win.location.hostname;
    if (hostname === 'localhost' || hostname === '127.0.0.1') {
      return 'http://localhost:8001';
    }
    if (hostname !== 'localhost' && hostname !== '127.0.0.1') return '';
  }
  if (env.NODE_ENV === 'development') return 'http://localhost:8001';
  return '';
}

export const getApiBaseUrl = (): string => {
  const url = getApiBaseUrlFromEnv(process.env, typeof window !== 'undefined' ? window : undefined);
  if (typeof window !== 'undefined' && !url && window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1') {
    console.warn('[TubeQuant] NEXT_PUBLIC_API_URL não definida no build. Defina em Vercel (Production) e faça redeploy.');
  }
  return url;
};

/** Usado por auth/discovery: valor no carregamento do módulo. Em produção a URL vem do layout (runtime). */
export const API_BASE_URL = getApiBaseUrl();

export const getAuthHeaders = () => {
  const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : null;
  return {
    'Content-Type': 'application/json',
    ...(token && { 'Authorization': `Bearer ${token}` })
  };
};

export const API_ENDPOINTS = {
  auth: {
    login: '/api/auth/login',
    register: '/api/auth/register',
    me: '/api/auth/me',
  },
  health: '/health',
} as const;
