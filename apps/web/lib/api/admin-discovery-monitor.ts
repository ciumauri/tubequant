/**
 * Monitor admin do índice discovery: contagens por país, logs do worker Celery e disparo de jobs.
 */
import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

export interface AdminDiscoveryStatsByCountry {
  total_indexed: number
  by_country: Record<string, number>
}

export interface AdminDiscoveryJobLogItem {
  id: number
  job_name: string
  level: string
  message: string
  payload?: Record<string, unknown> | unknown[] | null
  created_at: string
}

export type AdminDiscoveryQueueableJob =
  | 'warm_discovery_cache_regions'
  | 'seed_discovery_popular_queries'
  | 'refresh_discovery_cache'
  | 'backfill_discovery_published_at'

function authHeaders(): HeadersInit {
  const token = getStoredToken()
  const h: HeadersInit = { 'Content-Type': 'application/json' }
  if (token) (h as Record<string, string>)['Authorization'] = `Bearer ${token}`
  return h
}

export async function getAdminDiscoveryIndexCountryCounts(): Promise<AdminDiscoveryStatsByCountry> {
  const res = await fetch(`${getApiBaseUrl()}/api/admin/discovery/index-country-counts`, {
    headers: authHeaders(),
  })
  if (!res.ok)
    throw new Error(res.status === 403 ? 'Acesso restrito a administradores' : 'Erro ao carregar contagens')
  return res.json()
}

export async function getAdminDiscoveryJobLogs(options?: {
  limit?: number
  jobName?: string
}): Promise<{ items: AdminDiscoveryJobLogItem[] }> {
  const limit = options?.limit ?? 50
  const params = new URLSearchParams({ limit: String(limit) })
  if (options?.jobName?.trim()) params.set('job_name', options.jobName.trim())
  const res = await fetch(`${getApiBaseUrl()}/api/admin/discovery/job-logs?${params}`, {
    headers: authHeaders(),
  })
  if (!res.ok)
    throw new Error(res.status === 403 ? 'Acesso restrito a administradores' : 'Erro ao carregar logs')
  return res.json()
}

export async function queueAdminDiscoveryJob(job: AdminDiscoveryQueueableJob): Promise<{
  ok: boolean
  queued: boolean
  task_id: string | null
}> {
  const res = await fetch(`${getApiBaseUrl()}/api/admin/discovery/jobs/${job}`, {
    method: 'POST',
    headers: authHeaders(),
    body: '{}',
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    const detail =
      typeof err.detail === 'string'
        ? err.detail
        : res.status === 503
          ? 'Fila Celery indisponível'
          : 'Erro ao enfileirar job'
    throw new Error(detail)
  }
  return res.json()
}

export interface AdminDiscoveryTaskStatus {
  task_id: string
  state: string
  ready: boolean
  error_message: string | null
}

export async function getAdminDiscoveryTaskStatus(taskId: string): Promise<AdminDiscoveryTaskStatus> {
  const tid = encodeURIComponent(taskId.trim())
  const res = await fetch(`${getApiBaseUrl()}/api/admin/discovery/tasks/${tid}/status`, {
    headers: authHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    const detail = typeof err.detail === 'string' ? err.detail : 'Erro ao consultar estado da tarefa'
    throw new Error(detail)
  }
  return res.json()
}
