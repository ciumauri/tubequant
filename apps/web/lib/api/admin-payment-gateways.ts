/**
 * Admin: gateways Stripe, Mercado Pago e encaminhamento PIX/cartão.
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

export type StripeMode = 'live' | 'test'

export interface CommissionTier {
  sales_min_brl: number
  sales_max_brl: number | null
  platform_fee_percent: number
}

export interface AdminStripeSettings {
  stripe_mode: string
  stripe_live_publishable_key: string | null
  stripe_test_publishable_key: string | null
  live_secret_configured: boolean
  test_secret_configured: boolean
  live_webhook_secret_configured: boolean
  test_webhook_secret_configured: boolean
  commission_tiers: CommissionTier[]
}

export type AdminStripeSettingsPatch = {
  stripe_mode?: StripeMode
  stripe_live_publishable_key?: string | null
  stripe_test_publishable_key?: string | null
  stripe_live_secret?: string | null
  stripe_test_secret?: string | null
  stripe_live_webhook_secret?: string | null
  stripe_test_webhook_secret?: string | null
  commission_tiers?: CommissionTier[] | null
}

export async function getAdminStripeSettings(): Promise<AdminStripeSettings> {
  return adminFetch<AdminStripeSettings>(`${adminBase()}/stripe-settings`)
}

export async function patchAdminStripeSettings(body: AdminStripeSettingsPatch): Promise<AdminStripeSettings> {
  return adminFetch<AdminStripeSettings>(`${adminBase()}/stripe-settings`, {
    method: 'PATCH',
    body: JSON.stringify(body),
  })
}

export type MercadoPagoMode = 'production' | 'test'

export interface AdminMercadoPagoSettings {
  mp_mode: string
  production_public_key: string | null
  test_public_key: string | null
  production_access_token_configured: boolean
  test_access_token_configured: boolean
  production_webhook_secret_configured: boolean
  test_webhook_secret_configured: boolean
}

export type AdminMercadoPagoSettingsPatch = {
  mp_mode?: MercadoPagoMode
  production_public_key?: string | null
  test_public_key?: string | null
  production_access_token?: string | null
  test_access_token?: string | null
  production_webhook_secret?: string | null
  test_webhook_secret?: string | null
}

export async function getAdminMercadoPagoSettings(): Promise<AdminMercadoPagoSettings> {
  return adminFetch<AdminMercadoPagoSettings>(`${adminBase()}/mercado-pago-settings`)
}

export async function patchAdminMercadoPagoSettings(
  body: AdminMercadoPagoSettingsPatch
): Promise<AdminMercadoPagoSettings> {
  return adminFetch<AdminMercadoPagoSettings>(`${adminBase()}/mercado-pago-settings`, {
    method: 'PATCH',
    body: JSON.stringify(body),
  })
}

export type PaymentRoutingProvider = 'none' | 'stripe' | 'mercado_pago'

export interface AdminPaymentRouting {
  pix_provider: PaymentRoutingProvider
  card_provider: PaymentRoutingProvider
}

export type AdminPaymentRoutingPatch = {
  pix_provider?: PaymentRoutingProvider
  card_provider?: PaymentRoutingProvider
}

export async function getAdminPaymentRouting(): Promise<AdminPaymentRouting> {
  return adminFetch<AdminPaymentRouting>(`${adminBase()}/payment-routing`)
}

export async function patchAdminPaymentRouting(body: AdminPaymentRoutingPatch): Promise<AdminPaymentRouting> {
  return adminFetch<AdminPaymentRouting>(`${adminBase()}/payment-routing`, {
    method: 'PATCH',
    body: JSON.stringify(body),
  })
}

export interface AdminPlanPrices {
  starter_price_brl: string
  creator_price_brl: string
  pro_price_brl: string
}

export type AdminPlanPricesPatch = {
  starter_price_brl?: string | null
  creator_price_brl?: string | null
  pro_price_brl?: string | null
}

export async function getAdminPlanPrices(): Promise<AdminPlanPrices> {
  return adminFetch<AdminPlanPrices>(`${adminBase()}/plan-prices`)
}

export async function patchAdminPlanPrices(body: AdminPlanPricesPatch): Promise<AdminPlanPrices> {
  return adminFetch<AdminPlanPrices>(`${adminBase()}/plan-prices`, {
    method: 'PATCH',
    body: JSON.stringify(body),
  })
}
