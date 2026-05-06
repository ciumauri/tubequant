/**
 * Idiomas de roteiro/canal: lista efetiva (starter) e gestão admin (whitelist).
 */

import { getApiBaseUrl, getAuthHeaders } from './config';

export type ScriptLocaleOption = { value: string; label: string };

/** Lista aplicada nos selectores (respeita whitelist do admin). */
export async function getStarterScriptLocales(): Promise<ScriptLocaleOption[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/starter/script-locales`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error('Falha ao carregar idiomas da plataforma');
  const data = await res.json();
  return (data.locales ?? []) as ScriptLocaleOption[];
}

export type ScriptLocalesAdminResponse = {
  catalog: ScriptLocaleOption[];
  enabled_values: string[];
  restriction_active: boolean;
  enabled_values_source: string;
};

const adminBase = () => `${getApiBaseUrl()}/api/admin/script-locales`;

async function adminFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
      ...options.headers,
    },
  });
  if (!res.ok) {
    let message = res.statusText;
    try {
      const data = await res.json();
      message = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail ?? message);
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return res.json();
}

export async function getAdminScriptLocales(): Promise<ScriptLocalesAdminResponse> {
  return adminFetch<ScriptLocalesAdminResponse>(adminBase());
}

export async function updateAdminScriptLocales(
  enabled_locale_values: string[]
): Promise<ScriptLocalesAdminResponse> {
  return adminFetch<ScriptLocalesAdminResponse>(adminBase(), {
    method: 'PUT',
    body: JSON.stringify({ enabled_locale_values }),
  });
}
