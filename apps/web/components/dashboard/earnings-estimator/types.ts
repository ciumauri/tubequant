export interface CPMBenchmark {
  niche: string
  country_code: string
  cpm_min: number
  cpm_avg: number
  cpm_max: number
  confidence_level: 'high' | 'medium' | 'low'
}

export interface EarningsEstimate {
  channel_id: string
  period: 'monthly' | 'annual'
  currency: string
  estimated_views: number
  earnings: {
    min_usd: number
    avg_usd: number
    max_usd: number
  }
  cpm: {
    min: number
    avg: number
    max: number
  }
  confidence: 'high' | 'medium' | 'low'
  last_updated: string
}

export interface EarningsData {
  estimate: EarningsEstimate | null
  benchmarks: CPMBenchmark[]
  loading: boolean
  error: string | null
}

export const EARNINGS_COUNTRIES = [
  { code: 'US', name: 'Estados Unidos' },
  { code: 'BR', name: 'Brasil' },
  { code: 'UK', name: 'Reino Unido' },
  { code: 'CA', name: 'Canadá' },
  { code: 'AU', name: 'Austrália' },
  { code: 'DE', name: 'Alemanha' },
  { code: 'FR', name: 'França' },
  { code: 'ES', name: 'Espanha' },
  { code: 'IT', name: 'Itália' },
  { code: 'MX', name: 'México' },
  { code: 'AR', name: 'Argentina' },
] as const

export const EARNINGS_NICHES = [
  'financas', 'tecnologia', 'entretenimento', 'jogos',
  'educação', 'beleza', 'moda', 'culinária', 'viagem',
  'esportes', 'saúde', 'negócios', 'música', 'comédia',
] as const

export function getConfidenceColor(confidence: string): string {
  switch (confidence) {
    case 'high': return 'bg-green-100 text-green-800 border-green-200'
    case 'medium': return 'bg-yellow-100 text-yellow-800 border-yellow-200'
    case 'low': return 'bg-red-100 text-red-800 border-red-200'
    default: return 'bg-gray-100 text-gray-800 border-gray-200'
  }
}

export function getConfidenceText(confidence: string): string {
  switch (confidence) {
    case 'high': return 'Alta'
    case 'medium': return 'Média'
    case 'low': return 'Baixa'
    default: return 'Desconhecida'
  }
}

export function formatEarningsCurrency(value: number): string {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(value)
}

export function formatEarningsNumber(value: number): string {
  return new Intl.NumberFormat('en-US').format(value)
}
