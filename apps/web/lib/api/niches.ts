/**
 * API de nichos — explorar nichos dos canais (segmento para CPM/análises, não categoria YouTube).
 */

import { API_BASE_URL, getApiBaseUrl, getAuthHeaders } from './config'
import { getStoredToken } from './auth'

export interface NicheItem {
  id: string
  name: string
  category: string
  avg_vph: number
  total_channels: number
  total_videos: string
  growth: number
  saturation: 'low' | 'medium' | 'high'
  trend: number[]
  trend_color_var: 'success' | 'warning' | 'destructive' | 'info'
  hot: boolean
}

export interface NicheExploreResponse {
  niches: NicheItem[]
  total_hot: number
  total_monitored: number
  max_growth: number
}

/**
 * Busca nichos para explorar do backend
 */
export async function getNichesExplore(): Promise<NicheExploreResponse> {
  const token = getStoredToken()
  const headers = getAuthHeaders()
  
  const response = await fetch(`${getApiBaseUrl()}/api/niches/explore`, {
    method: 'GET',
    headers,
  })
  
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    const errorMessage = errorData.detail || 'Erro ao carregar nichos'
    throw new Error(errorMessage)
  }
  
  return response.json()
}

// Exporta SUGGESTED_CATEGORIES do category-auto
// Como category-auto.ts não exporta SUGGESTED_CATEGORIES, vamos defini-lo aqui
export const SUGGESTED_CATEGORIES = [
  'Tecnologia',
  'Finanças', 
  'Gaming',
  'Saúde',
  'Educação',
  'Culinária',
  'IA Generativa',
  'Renda Extra Online',
] as const
