'use client'

import { useCallback, useEffect, useState } from 'react'
import {
  getBillingPaymentConfig,
  DEFAULT_PLAN_PRICES_BRL,
  formatPlanPriceBrl,
  type PlanName,
} from '@/lib/api/billing'

/**
 * Preços mensais BRL vindos do mesmo endpoint público que o billing (`/api/billing/payment-config`).
 * Mantém defaults até o fetch; falha silenciosa — mesma política que a página de planos autenticada.
 */
export function usePlanPricesBrl() {
  const [pricesDot, setPricesDot] = useState<Record<PlanName, string>>(DEFAULT_PLAN_PRICES_BRL)

  useEffect(() => {
    let cancelled = false
    void getBillingPaymentConfig()
      .then((c) => {
        if (cancelled || !c.plan_prices_brl) return
        setPricesDot({
          starter: c.plan_prices_brl.starter,
          creator: c.plan_prices_brl.creator,
          pro: c.plan_prices_brl.pro,
        })
      })
      .catch(() => {
        /* mantém defaults */
      })
    return () => {
      cancelled = true
    }
  }, [])

  const format = useCallback(
    (plan: PlanName) => formatPlanPriceBrl(pricesDot[plan]),
    [pricesDot]
  )

  return { pricesDot, format }
}
