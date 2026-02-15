const LOG_PREFIX = '[TubeQuant API]';

/**
 * Configuração da API TubeQuant.
 * Em produção (Vercel): o front usa SEMPRE a mesma origem (''). As requisições
 * vão para /api/* e o next.config.js (rewrites) encaminha para o backend.
 * Defina NEXT_PUBLIC_API_URL no Vercel = URL do backend e faça redeploy.
 */

export function getApiBaseUrlFromEnv(
  env: NodeJS.ProcessEnv,
  win: Window | undefined
): string {
  const envUrl = (env.NEXT_PUBLIC_SERVER_URL || env.NEXT_PUBLIC_API_URL || '').trim();
  const hostname = typeof win !== 'undefined' ? win?.location?.hostname : undefined;
  const isBrowser = typeof win !== 'undefined';

  if (typeof console !== 'undefined' && console.info) {
    console.info(LOG_PREFIX, 'getApiBaseUrlFromEnv', {
      NEXT_PUBLIC_API_URL: env.NEXT_PUBLIC_API_URL ?? '(não definido)',
      NEXT_PUBLIC_SERVER_URL: env.NEXT_PUBLIC_SERVER_URL ?? '(não definido)',
      envUrl: envUrl || '(vazio)',
      hostname: hostname ?? '(SSR)',
      isBrowser,
    });
  }

  if (envUrl && envUrl.includes('backend:8001')) {
    if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL: http://localhost:8001 (backend:8001)');
    return 'http://localhost:8001';
  }
  if (envUrl && envUrl.includes('backend:8000')) {
    if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL: http://localhost:8000 (backend:8000)');
    return 'http://localhost:8000';
  }
  if (envUrl && isBrowser && (hostname === 'localhost' || hostname === '127.0.0.1')) {
    const url = envUrl.replace(/\/$/, '');
    if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL (local env):', url);
    return url;
  }
  if (isBrowser && hostname !== 'localhost' && hostname !== '127.0.0.1') {
    if (typeof console !== 'undefined') {
      console.info(LOG_PREFIX, '→ base URL: "" (produção, mesma origem, rewrite /api/*)');
      if (!envUrl && console.warn) {
        console.warn(
          LOG_PREFIX,
          'NEXT_PUBLIC_API_URL não está definido no Vercel. Defina em Settings → Environment Variables e faça redeploy, senão /api/* não será encaminhado ao backend.'
        );
      }
    }
    return '';
  }
  if (isBrowser) {
    if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL: http://localhost:8001 (browser local)');
    return 'http://localhost:8001';
  }
  if (env.NODE_ENV === 'production') {
    if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL: "" (SSR production)');
    return '';
  }
  if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL: http://localhost:8001 (SSR default)');
  return 'http://localhost:8001';
}

export const getApiBaseUrl = () =>
  getApiBaseUrlFromEnv(process.env, typeof window !== 'undefined' ? window : undefined);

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
