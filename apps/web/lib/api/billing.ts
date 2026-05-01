'use client'

import { getApiBaseUrl } from './config'
import { getAuthHeaders } from './config'

export type PlanName = 'starter' | 'creator' | 'pro'

/** Extrai mensagem legível de `detail` em 400/422 (string ou lista de erros Pydantic). */
export function formatBillingApiDetail(detail: unknown, fallback = 'Erro na API'): string {
  if (detail == null || detail === '') return fallback
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const parts = detail.map((item: unknown) => {
      if (typeof item !== 'object' || item === null) return String(item)
      const o = item as { msg?: string; loc?: unknown[] }
      const loc = Array.isArray(o.loc)
        ? o.loc
            .map((x) => (typeof x === 'string' || typeof x === 'number' ? String(x) : ''))
            .filter(Boolean)
            .join(' → ')
        : ''
      const msg = typeof o.msg === 'string' ? o.msg : ''
      return loc ? `${loc}: ${msg}` : msg || JSON.stringify(item)
    })
    const s = parts.filter(Boolean).join('; ')
    return s || fallback
  }
  return fallback
}

export interface CreateCheckoutSessionResponse {
  url: string
}

export type GatewayProvider = 'stripe' | 'mercado_pago'

export interface CheckoutMethodInfoDto {
  enabled: boolean
  /** `null` quando o método está desligado ou sem gateway. */
  provider: GatewayProvider | null
  display_name: string
}

/** Preços mensais em BRL (ex. \"47.00\") — definidos no admin; fallback só para UI antes do fetch. */
export interface PlanPricesBrlDto {
  starter: string
  creator: string
  pro: string
}

export interface BillingPaymentConfigDto {
  pix: CheckoutMethodInfoDto
  card: CheckoutMethodInfoDto
  stripe: { publishable_key: string }
  mercado_pago: { public_key: string }
  plan_prices_brl: PlanPricesBrlDto
}

/** Valores por defeito alinhados à migração inicial (admin pode alterar). */
export const DEFAULT_PLAN_PRICES_BRL: Record<PlanName, string> = {
  starter: '47.00',
  creator: '97.00',
  pro: '197.00',
}

/**
 * Configuração pública de gateways (sem JWT).
 */
export async function getBillingPaymentConfig(): Promise<BillingPaymentConfigDto> {
  const res = await fetch(`${getApiBaseUrl()}/api/billing/payment-config`)
  if (!res.ok) {
    throw new Error('Erro ao carregar configuração de pagamento')
  }
  return res.json()
}

/**
 * Cria uma sessão Stripe Checkout para o plano e retorna a URL para redirecionar.
 */
export async function createCheckoutSession(planName: PlanName): Promise<CreateCheckoutSessionResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/billing/create-checkout-session`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({ plan_name: planName }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || res.statusText || 'Erro ao criar checkout')
  }
  return res.json()
}

export interface MercadoPagoPixPlanPaymentResponse {
  payment_id: number
  status: string
  qr_code: string
  qr_code_base64: string
  checkout_session_id: string
}

export async function createMercadoPagoPixPlanPayment(body: {
  plan_name: PlanName
  transaction_amount: string
  payer_email: string
  payer_full_name: string
  payer_tax_id: string
  description?: string | null
}): Promise<MercadoPagoPixPlanPaymentResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/billing/mercadopago/pix-payment`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(formatBillingApiDetail(err.detail, 'Erro ao criar pagamento PIX'))
  }
  return res.json()
}

export interface BillingCheckoutPollDto {
  status: string
  subscription_plan?: string | null
  error?: string | null
}

export async function pollBillingCheckoutSession(sessionId: string): Promise<BillingCheckoutPollDto> {
  const res = await fetch(`${getApiBaseUrl()}/api/billing/sessions/${sessionId}/poll`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao consultar sessão')
  }
  return res.json()
}
