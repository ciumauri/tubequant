/**
 * API de administração: listagem e exclusão de usuários (requer role ADMIN).
 */

import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

export type AdminUserRole = 'USER' | 'ADMIN'

export interface AdminUser {
  id: string
  email: string
  role: AdminUserRole
  subscription_plan: string
  trial_ends_at: string | null
  /** Trial Starter ativo (data fim &gt; agora). */
  trial_active: boolean
  /** Número de linhas em billing_checkout_sessions. */
  billing_sessions_total: number
  /** Sessões com pagamento concluído (status fulfilled). */
  billing_fulfilled_count: number
  /** Data/hora do último pagamento concluído, se houver. */
  last_fulfilled_payment_at: string | null
  created_at: string
}

export interface AdminUsersResponse {
  items: AdminUser[]
  total: number
  skip: number
  limit: number
}

const getAdminApiBase = () => `${getApiBaseUrl()}/api/admin`

async function adminFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')

  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      ...options.headers,
    },
  })

  if (!response.ok) {
    let message = response.statusText
    try {
      const data = await response.json()
      message = data.detail || data.message || message
    } catch {
      // ignore
    }
    throw new Error(message)
  }

  if (response.status === 204) return undefined as T
  return response.json()
}

export async function adminListUsers(options: {
  skip?: number
  limit?: number
  role?: AdminUserRole
  search_email?: string
}): Promise<AdminUsersResponse> {
  const params = new URLSearchParams()
  if (options.skip !== undefined) params.append('skip', String(options.skip))
  if (options.limit !== undefined) params.append('limit', String(options.limit))
  if (options.role) params.append('role', options.role)
  if (options.search_email) params.append('search_email', options.search_email)

  return adminFetch<AdminUsersResponse>(`${getAdminApiBase()}/users?${params.toString()}`)
}

export async function adminDeleteUser(userId: string): Promise<void> {
  await adminFetch<void>(`${getAdminApiBase()}/users/${userId}`, { method: 'DELETE' })
}

export type SubscriptionPlan = 'starter' | 'creator' | 'pro' | 'enterprise'

export const PLAN_LABELS: Record<SubscriptionPlan, string> = {
  starter:    'Starter',
  creator:    'Creator',
  pro:        'Pro',
  enterprise: 'Enterprise',
}

export async function adminUpdateUserPlan(userId: string, plan: SubscriptionPlan): Promise<AdminUser> {
  return adminFetch<AdminUser>(`${getAdminApiBase()}/users/${userId}/plan`, {
    method: 'PATCH',
    body: JSON.stringify({ plan }),
  })
}
