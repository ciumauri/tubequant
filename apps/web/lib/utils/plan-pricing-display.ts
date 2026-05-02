import { formatPlanPriceBrl } from '@/lib/api/billing'

/** Preço anual com desconto de N meses (ex.: paga 10, usa 12 → 2 meses grátis). */
export function formatAnnualFromMonthlyDot(
  monthlyDot: string,
  monthsPaid = 10
): { annualDot: string; formatted: string } | null {
  const n = parseFloat(String(monthlyDot).replace(',', '.'))
  if (Number.isNaN(n) || n <= 0) return null
  const annual = n * monthsPaid
  const annualDot = annual.toFixed(2)
  return { annualDot, formatted: formatPlanPriceBrl(annualDot) }
}
