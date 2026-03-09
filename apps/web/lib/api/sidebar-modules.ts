/**
 * API de visibilidade dos módulos do sidebar.
 * GET: qualquer usuário autenticado.
 * PUT (update): apenas ADMIN.
 */

import { getApiBaseUrl, getAuthHeaders } from './config'

export type SidebarVisibility = 'hidden' | 'test' | 'active'

/** Mapa page_id -> visibility. Front: ocultar se hidden; test só para admin; active todos. */
export type SidebarModulesMap = Record<string, SidebarVisibility>

export async function getSidebarModules(): Promise<SidebarModulesMap> {
  const res = await fetch(`${getApiBaseUrl()}/api/sidebar-modules`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) throw new Error('Erro ao carregar módulos do menu')
  return res.json()
}

/** Atualiza visibilidade dos módulos. Requer role ADMIN. */
export async function updateSidebarModules(modules: SidebarModulesMap): Promise<SidebarModulesMap> {
  const res = await fetch(`${getApiBaseUrl()}/api/admin/sidebar-modules`, {
    method: 'PUT',
    headers: {
      ...getAuthHeaders(),
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ modules }),
  })
  if (!res.ok) throw new Error('Erro ao salvar visibilidade dos módulos')
  return res.json()
}
