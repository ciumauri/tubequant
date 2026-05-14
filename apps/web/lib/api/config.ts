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
  const isBrowser = typeof win !== 'undefined';
  const hostname = isBrowser ? win?.location?.hostname : undefined;

  if (envUrl && envUrl.includes('backend:8001')) {
    if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL: http://localhost:8001 (backend:8001)');
    return 'http://localhost:8001';
  }
  if (envUrl && envUrl.includes('backend:8000')) {
    if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL: http://localhost:8000 (backend:8000)');
    return 'http://localhost:8000';
  }
  if (envUrl && !envUrl.includes('backend:')) {
    const url = envUrl.replace(/\/$/, '');
    if (typeof console !== 'undefined' && console.info) console.info(LOG_PREFIX, '→ base URL (env):', url);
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
  if (isBrowser && (hostname === 'localhost' || hostname === '127.0.0.1')) {
    const apiHost = hostname === '127.0.0.1' ? '127.0.0.1' : 'localhost';
    return `http://${apiHost}:8001`;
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

/** Base URL da API (valor no carregamento do módulo). Preferir getApiBaseUrl() quando a URL pode mudar em runtime (ex.: injetada no layout). */
export const API_BASE_URL = getApiBaseUrl();

/** Headers padrão para requisições JSON. */
export const API_JSON_HEADERS: HeadersInit = {
  'Content-Type': 'application/json',
};

/** Log de erro de conexão com a API (ex.: auth). */
export function logApiConnectionError(err: unknown, baseUrl: string): void {
  if (typeof console !== 'undefined' && console.error) {
    console.error(LOG_PREFIX, 'Erro de conexão com a API:', baseUrl || '(sem URL)', err);
  }
}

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
