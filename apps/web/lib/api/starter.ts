'use client'

import { API_BASE_URL, getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

// Types para o Starter AI
export interface Niche {
  id: number
  name: string
  category?: string
  description?: string
  created_at: string
}

export interface Subniche {
  id: number
  niche_id: number
  name: string
  description?: string
  created_at: string
}

export interface NicheScore {
  id: number
  niche_id: number
  score: number
  competition_score: number
  growth_score: number
  monetization_score: number
  outlier_rate: number
  avg_vph: number
  calculated_at: string
}

export interface SubnicheScore {
  id: number
  subniche_id: number
  score: number
  competition_score: number
  growth_score: number
  monetization_score: number
  outlier_rate: number
  avg_vph: number
  calculated_at: string
}

export interface NicheWithScore extends Niche {
  score?: number
  competition_score?: number
  growth_score?: number
  monetization_score?: number
  outlier_rate?: number
  avg_vph?: number
  score_calculated_at?: string
}

export interface SubnicheWithScore extends Subniche {
  score?: number
  competition_score?: number
  growth_score?: number
  monetization_score?: number
  outlier_rate?: number
  avg_vph?: number
  score_calculated_at?: string
}

export interface VideoFormat {
  id: number
  niche_id: number
  name: string
  description: string
  structure: string
  cta_suggestions: string[]
  example_titles: string[]
  created_at: string
}

export interface ContentPlan {
  id: number
  user_id: string
  niche_id: number
  subniche_id?: number
  title: string
  description: string
  duration_days: number
  plan_json: string
  status: 'active' | 'completed' | 'paused'
  created_at: string
  updated_at: string
}

export interface UserProgress {
  id: number
  user_id: string
  content_plan_id: number
  day: number
  completed: boolean
  notes?: string
  created_at: string
  updated_at: string
}

export interface RecommendationRequest {
  goal?: 'income' | 'growth' | 'engagement'
  time_available?: 'low' | 'medium' | 'high'
  country?: string
  language?: string
  experience_level?: 'beginner' | 'intermediate' | 'advanced'
}

export interface RecommendationResponse {
  niches: NicheWithScore[]
  subniches: SubnicheWithScore[]
  total_results: number
  filters_applied: Record<string, any>
}

export interface ContentPlanGenerationRequest {
  niche_id: number
  subniche_id?: number
  goal?: string
  duration_days?: number
  experience_level?: 'beginner' | 'intermediate' | 'advanced'
}

export interface ContentPlanGenerationResponse {
  content_plan: ContentPlan
  daily_tasks: string[]
  video_formats: VideoFormat[]
  success_metrics: string[]
  tips: string[]
}

export interface ProgressUpdateRequest {
  day: number
  completed: boolean
  notes?: string
}

export interface ProgressUpdateResponse {
  progress: UserProgress
  completion_percentage: number
  next_task: string
  milestone_achieved?: string
}

// API Client Functions
export async function getNiches(params?: {
  limit?: number
  offset?: number
  category?: string
  min_score?: number
}): Promise<{ niches: NicheWithScore[]; total: number }> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const searchParams = new URLSearchParams()
  
  if (params?.limit) searchParams.set('limit', params.limit.toString())
  if (params?.offset) searchParams.set('offset', params.offset.toString())
  if (params?.category) searchParams.set('category', params.category)
  if (params?.min_score) searchParams.set('min_score', params.min_score.toString())

  const response = await fetch(`${API_BASE_URL}/api/starter/niches?${searchParams.toString()}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  if (!response.ok) throw new Error('Failed to fetch niches')
  return response.json()
}

export async function getNicheById(id: number): Promise<NicheWithScore> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const response = await fetch(`${API_BASE_URL}/api/starter/niches/${id}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  if (!response.ok) throw new Error('Failed to fetch niche')
  return response.json()
}

export async function getSubnichesByNicheId(
  nicheId: number,
  params?: { limit?: number; offset?: number }
): Promise<{ subniches: SubnicheWithScore[]; total: number }> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const searchParams = new URLSearchParams()
  
  if (params?.limit) searchParams.set('limit', params.limit.toString())
  if (params?.offset) searchParams.set('offset', params.offset.toString())

  const response = await fetch(`${API_BASE_URL}/api/starter/niches/${nicheId}/subniches?${searchParams.toString()}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  if (!response.ok) throw new Error('Failed to fetch subniches')
  return response.json()
}

export async function getVideoFormatsBySubnicheId(
  subnicheId: number,
  params?: { limit?: number; offset?: number }
): Promise<{ formats: VideoFormat[]; total: number }> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const searchParams = new URLSearchParams()
  
  if (params?.limit) searchParams.set('limit', params.limit.toString())
  if (params?.offset) searchParams.set('offset', params.offset.toString())

  const response = await fetch(`${API_BASE_URL}/api/starter/subniches/${subnicheId}/formats?${searchParams.toString()}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  if (!response.ok) throw new Error('Failed to fetch video formats')
  return response.json()
}

export async function getRecommendations(
  request: RecommendationRequest
): Promise<RecommendationResponse> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const searchParams = new URLSearchParams()
  
  // Mapear valores do frontend para o backend
  const goalMap = {
    'income': 'income',
    'growth': 'business', 
    'engagement': 'personal'
  }
  
  if (request.goal) {
    const mappedGoal = goalMap[request.goal] || 'income'
    searchParams.set('goal', mappedGoal)
  }
  if (request.time_available) {
    const timeMap = {
      'low': 5,
      'medium': 15,
      'high': 30
    }
    searchParams.set('time_available_hours', (timeMap[request.time_available] || 15).toString())
  }
  if (request.country) searchParams.set('country', request.country)
  if (request.language) searchParams.set('language', request.language)
  if (request.experience_level) {
    const expMap = {
      'beginner': 'beginner',
      'intermediate': 'intermediate', 
      'advanced': 'advanced'
    }
    searchParams.set('experience_level', expMap[request.experience_level] || 'beginner')
  }

  const response = await fetch(`${API_BASE_URL}/api/starter/recommendations?${searchParams.toString()}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  if (!response.ok) throw new Error('Failed to get recommendations')
  return response.json()
}

export async function generateContentPlan(
  request: ContentPlanGenerationRequest
): Promise<ContentPlanGenerationResponse> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const response = await fetch(`${API_BASE_URL}/api/starter/content-plan`, {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify(request)
  })
  if (!response.ok) throw new Error('Failed to generate content plan')
  return response.json()
}

export async function getContentPlans(
  userId: string,
  params?: { limit?: number; offset?: number; status?: string }
): Promise<{ plans: ContentPlan[]; total: number }> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const searchParams = new URLSearchParams()
  
  if (params?.limit) searchParams.set('limit', params.limit.toString())
  if (params?.offset) searchParams.set('offset', params.offset.toString())
  if (params?.status) searchParams.set('status', params.status)

  const response = await fetch(`${API_BASE_URL}/api/starter/content-plans?${searchParams.toString()}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  if (!response.ok) throw new Error('Failed to fetch content plans')
  return response.json()
}

export async function getContentPlanById(id: number): Promise<ContentPlan> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const response = await fetch(`${API_BASE_URL}/api/starter/content-plan/${id}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  if (!response.ok) throw new Error('Failed to fetch content plan')
  return response.json()
}

export async function updateContentPlanProgress(
  planId: number,
  request: ProgressUpdateRequest
): Promise<ProgressUpdateResponse> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const response = await fetch(`${API_BASE_URL}/api/starter/content-plan/${planId}/progress`, {
    method: 'PATCH',
    headers: { 
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify(request)
  })
  if (!response.ok) throw new Error('Failed to update progress')
  return response.json()
}

export async function getContentPlanProgress(
  planId: number
): Promise<{ progress: UserProgress[]; completion_percentage: number }> {
  const token = getStoredToken()
  if (!token) throw new Error('Usuário não autenticado')
  
  const response = await fetch(`${API_BASE_URL}/api/starter/content-plan/${planId}/progress`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  if (!response.ok) throw new Error('Failed to fetch progress')
  return response.json()
}
