/**
 * Admin: ledger unificado de pagamentos (todas as sessões billing_checkout_sessions).
 */

import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

const adminBase = () => `${getApiBaseUrl()}/api/admin`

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
      message = typeof data.detail === 'string' ? data.detail : data.message || message
    } catch {
      // ignore
    }
    throw new Error(message)
  }
  return response.json()
}

export interface AdminPaymentLedgerItem {
  session_id: string
  user_id: string
  user_email: string
  plan_name: string
  amount_brl: string
  status: string
  checkout_channel: string | null
  channel_label: string
  gateway: string
  gateway_label: string
  mercado_pago_payment_id: string | null
  stripe_payment_intent_id: string | null
  stripe_checkout_session_id: string | null
  created_at: string
  updated_at: string | null
}

export interface AdminPaymentLedgerResponse {
  items: AdminPaymentLedgerItem[]
  total: number
  skip: number
  limit: number
}

export type PaymentLedgerStatusFilter = 'all' | 'fulfilled' | 'pending'

export async function adminListPaymentLedger(options: {
  skip?: number
  limit?: number
  payment_status?: PaymentLedgerStatusFilter
  search_email?: string
  date_from?: string | null
  date_to?: string | null
}): Promise<AdminPaymentLedgerResponse> {
  const params = new URLSearchParams()
  if (options.skip !== undefined) params.append('skip', String(options.skip))
  if (options.limit !== undefined) params.append('limit', String(options.limit))
  if (options.payment_status && options.payment_status !== 'all') {
    params.append('payment_status', options.payment_status)
  }
  if (options.search_email?.trim()) params.append('search_email', options.search_email.trim())
  if (options.date_from?.trim()) params.append('date_from', options.date_from.trim())
  if (options.date_to?.trim()) params.append('date_to', options.date_to.trim())
  const q = params.toString()
  return adminFetch<AdminPaymentLedgerResponse>(
    `${adminBase()}/billing-payments${q ? `?${q}` : ''}`
  )
}
