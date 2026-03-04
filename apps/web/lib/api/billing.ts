'use client'

import { getApiBaseUrl } from './config'
import { getAuthHeaders } from './config'

export type PlanName = 'starter' | 'creator' | 'pro'

export interface CreateCheckoutSessionResponse {
  url: string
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
