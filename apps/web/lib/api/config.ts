/**
 * Configuração da API TubeQuant
 * Base URL vem somente de NEXT_PUBLIC_API_URL ou NEXT_PUBLIC_SERVER_URL.
 * Em produção (Vercel, etc.) defina uma das variáveis; sem isso as chamadas à API falham.
 */

export function getApiBaseUrlFromEnv(
  env: NodeJS.ProcessEnv,
  win: Window | undefined
): string {
  const envUrl = (env.NEXT_PUBLIC_API_URL || env.NEXT_PUBLIC_SERVER_URL || '').trim();

  if (envUrl && envUrl.includes('backend:8001')) return 'http://localhost:8001';
  if (envUrl && envUrl.includes('backend:8000')) return 'http://localhost:8000';
  if (envUrl) return envUrl.replace(/\/$/, '');

  // Sem variável definida: só localhost para dev; em produção é obrigatório definir NEXT_PUBLIC_API_URL
  if (typeof win !== 'undefined') {
    const hostname = win.location.hostname;
    if (hostname === 'localhost' || hostname === '127.0.0.1') {
      return 'http://localhost:8001';
    }
  }
  if (env.NODE_ENV === 'development') {
    return 'http://localhost:8001';
  }
  return '';
}

export const getApiBaseUrl = () =>
  getApiBaseUrlFromEnv(process.env, typeof window !== 'undefined' ? window : undefined);

export const API_BASE_URL = getApiBaseUrl();

/** Headers padrão para requisições JSON à API */
export const API_JSON_HEADERS: HeadersInit = {
  'Content-Type': 'application/json',
  Accept: 'application/json',
};

/**
 * Em caso de falha de rede (fetch), loga dicas no console para SSL/Mixed Content ou certificado.
 * Chamar no catch das requisições à API.
 */
export function logApiConnectionError(err: unknown, apiUrl: string): void {
  const msg = err instanceof Error ? err.message : String(err);
  const isNetwork =
    err instanceof TypeError ||
    /failed to fetch|network|load failed/i.test(msg) ||
    /certificate|ssl|mixed content|cors/i.test(msg);

  if (typeof console !== 'undefined' && isNetwork) {
    console.warn(
      '[TubeQuant API] Falha ao conectar:',
      msg,
      '\n→ Se o front está em HTTPS e a API em IP sem certificado válido, use um túnel (ex: Cloudflare Tunnel) e defina NEXT_PUBLIC_API_URL com a URL HTTPS do túnel.',
      '\n→ URL da API usada:',
      apiUrl
    );
  }
}

export const API_ENDPOINTS = {
  auth: {
    login: '/api/auth/login',
    register: '/api/auth/register',
    me: '/api/auth/me',
  },
  health: '/health',
} as const;
