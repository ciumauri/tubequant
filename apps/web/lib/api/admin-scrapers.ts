/**
 * API admin de scrapers: status, runs, interval, toggle, run-now.
 * Requer usuário com role ADMIN (token Bearer).
 */
import { getApiBaseUrl } from './config'
import { getStoredToken } from './auth'

export interface ScraperStatusItem {
  name: string
  interval_days: number
  last_run_at: string | null
  enabled: boolean
  next_run_at: string | null
  is_running?: boolean
}

export interface ScraperRunItem {
  id: number
  scraper_name: string
  status: string
  started_at: string
  finished_at: string | null
  duration_sec: number | null
  items_collected: number
  error_message: string | null
}

export interface ScraperExecutionResult {
  scraper_name: string
  executed: boolean
  status: string
  items_collected: number
  message: string
  started_at: string | null
  finished_at: string | null
}

function authHeaders(): HeadersInit {
  const token = getStoredToken()
  const h: HeadersInit = { 'Content-Type': 'application/json' }
  if (token) (h as Record<string, string>)['Authorization'] = `Bearer ${token}`
  return h
}

export async function getScrapersStatus(): Promise<ScraperStatusItem[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/admin/scrapers/status`, { headers: authHeaders() })
  if (!res.ok) throw new Error(res.status === 403 ? 'Acesso restrito a administradores' : 'Erro ao carregar status')
  return res.json()
}

export async function getScraperRuns(scraperName: string, limit = 20): Promise<ScraperRunItem[]> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/admin/scrapers/${encodeURIComponent(scraperName)}/runs?limit=${limit}`,
    { headers: authHeaders() }
  )
  if (!res.ok) throw new Error(res.status === 403 ? 'Acesso restrito a administradores' : 'Erro ao carregar runs')
  return res.json()
}

export async function updateScraperInterval(
  scraperName: string,
  run_interval_days: number
): Promise<{ scraper_name: string; run_interval_days: number }> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/admin/scrapers/${encodeURIComponent(scraperName)}/interval`,
    {
      method: 'PATCH',
      headers: authHeaders(),
      body: JSON.stringify({ run_interval_days }),
    }
  )
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao atualizar intervalo')
  }
  return res.json()
}

export async function toggleScraper(
  scraperName: string,
  enabled: boolean
): Promise<{ scraper_name: string; enabled: boolean }> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/admin/scrapers/${encodeURIComponent(scraperName)}/toggle`,
    {
      method: 'PATCH',
      headers: authHeaders(),
      body: JSON.stringify({ enabled }),
    }
  )
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao atualizar toggle')
  }
  return res.json()
}

export async function runScraperNow(scraperName: string): Promise<ScraperExecutionResult> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/admin/scrapers/${encodeURIComponent(scraperName)}/run-now`,
    { method: 'POST', headers: authHeaders() }
  )
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Erro ao executar scraper')
  }
  return res.json()
}
