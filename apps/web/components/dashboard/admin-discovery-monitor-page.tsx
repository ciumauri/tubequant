'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { Globe, Loader2, RefreshCw, TrendingUp, Activity } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { toast } from '@/lib/utils/toast'
import {
  getAdminDiscoveryIndexCountryCounts,
  getAdminDiscoveryJobLogs,
  queueAdminDiscoveryJob,
  type AdminDiscoveryJobLogItem,
  type AdminDiscoveryQueueableJob,
  type AdminDiscoveryStatsByCountry,
} from '@/lib/api/admin-discovery-monitor'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const POLL_MS = 3000

function payloadVideosAdded(payload: AdminDiscoveryJobLogItem['payload']): number | undefined {
  if (!payload || Array.isArray(payload)) return undefined
  const v = (payload as Record<string, unknown>).videos_added
  return typeof v === 'number' ? v : undefined
}

export function AdminDiscoveryMonitorPage() {
  useLocale()
  const [stats, setStats] = useState<AdminDiscoveryStatsByCountry | null>(null)
  const [logs, setLogs] = useState<AdminDiscoveryJobLogItem[]>([])
  const [loadingStats, setLoadingStats] = useState(true)
  const [queueing, setQueueing] = useState<AdminDiscoveryQueueableJob | null>(null)
  const logBoxRef = useRef<HTMLDivElement>(null)

  const loadStats = useCallback(async () => {
    try {
      const s = await getAdminDiscoveryIndexCountryCounts()
      setStats(s)
    } catch (e) {
      toast.error(t('adminDiscovery.statsError', 'Erro ao carregar contagens'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setLoadingStats(false)
    }
  }, [])

  const fetchLogs = useCallback(async () => {
    try {
      const res = await getAdminDiscoveryJobLogs({ limit: 40 })
      setLogs(res.items)
    } catch {
      /* polling silencioso */
    }
  }, [])

  useEffect(() => {
    loadStats()
  }, [loadStats])

  useEffect(() => {
    fetchLogs()
    const id = setInterval(fetchLogs, POLL_MS)
    return () => clearInterval(id)
  }, [fetchLogs])

  useEffect(() => {
    const el = logBoxRef.current
    if (!el) return
    el.scrollTop = el.scrollHeight
  }, [logs])

  const trigger = async (job: AdminDiscoveryQueueableJob) => {
    setQueueing(job)
    try {
      const out = await queueAdminDiscoveryJob(job)
      toast.success(
        t('adminDiscovery.queueOk', 'Job enfileirado'),
        out.task_id ? { description: `task_id: ${out.task_id}` } : undefined
      )
      fetchLogs()
    } catch (e) {
      toast.error(t('adminDiscovery.queueError', 'Erro ao enfileirar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setQueueing(null)
    }
  }

  const byCountrySorted =
    stats &&
    Object.entries(stats.by_country).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))

  return (
    <div data-slot="admin-discovery-monitor-page" className="flex flex-col gap-6">
      <Card className="card-neon border bg-surface-raised">
        <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-4">
          <div>
            <CardTitle className="text-base font-semibold">
              {t('adminDiscovery.volumeTitle', 'Volume no índice (por país)')}
            </CardTitle>
            <CardDescription>
              {t(
                'adminDiscovery.volumeHint',
                'Contagem de vídeos em youtube_video_discovery_cache — útil para badges e priorização de mercado.'
              )}
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="gap-2"
            onClick={() => {
              setLoadingStats(true)
              loadStats()
            }}
            disabled={loadingStats}
          >
            {loadingStats ? <Loader2 className="size-4 animate-spin" /> : <RefreshCw className="size-4" />}
            {t('common.refresh', 'Atualizar')}
          </Button>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {loadingStats && !stats ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" />
              {t('adminDiscovery.loadingStats', 'Carregando…')}
            </div>
          ) : stats ? (
            <>
              <div className="text-sm text-muted-foreground">
                {t('adminDiscovery.totalIndexed', 'Total indexados')}:{' '}
                <span className="font-semibold text-foreground">{stats.total_indexed.toLocaleString('pt-BR')}</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {byCountrySorted &&
                  byCountrySorted.map(([iso, n]) => (
                    <Badge key={iso} variant="secondary" className="font-mono text-xs">
                      {iso}{' '}
                      <span className="text-muted-foreground">
                        ({n.toLocaleString('pt-BR')} {t('adminDiscovery.videosShort', 'vids')})
                      </span>
                    </Badge>
                  ))}
              </div>
            </>
          ) : null}
        </CardContent>
      </Card>

      <Card className="card-neon border bg-surface-raised">
        <CardHeader>
          <CardTitle className="text-base font-semibold">
            {t('adminDiscovery.controlTitle', 'Disparar jobs (Celery)')}
          </CardTitle>
          <CardDescription>
            {t(
              'adminDiscovery.controlHint',
              'Enfileira tarefas na fila discovery — sem token no browser; requer worker ativo.'
            )}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Button
            type="button"
            className="justify-start gap-2"
            disabled={queueing !== null}
            onClick={() => trigger('warm_discovery_cache_regions')}
          >
            {queueing === 'warm_discovery_cache_regions' ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Globe className="size-4" />
            )}
            {t('adminDiscovery.btnWarm', 'Warm-up regional')}
          </Button>
          <Button
            type="button"
            variant="secondary"
            className="justify-start gap-2"
            disabled={queueing !== null}
            onClick={() => trigger('seed_discovery_popular_queries')}
          >
            {queueing === 'seed_discovery_popular_queries' ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <TrendingUp className="size-4" />
            )}
            {t('adminDiscovery.btnSeed', 'Seed queries populares')}
          </Button>
          <Button
            type="button"
            variant="outline"
            className="justify-start gap-2 sm:col-span-2 lg:col-span-1"
            disabled={queueing !== null}
            onClick={() => trigger('refresh_discovery_cache')}
          >
            {queueing === 'refresh_discovery_cache' ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Activity className="size-4" />
            )}
            {t('adminDiscovery.btnRefresh', 'Refresh métricas / purge')}
          </Button>
        </CardContent>
      </Card>

      <Card className="card-neon overflow-hidden border bg-surface-raised">
        <CardHeader className="pb-2">
          <CardTitle className="text-base font-semibold">
            {t('adminDiscovery.logTitle', 'Worker logs')}
          </CardTitle>
          <CardDescription>{t('adminDiscovery.logHint', 'Polling a cada 3s — mais recente em baixo.')}</CardDescription>
        </CardHeader>
        <CardContent>
          <div
            ref={logBoxRef}
            className="max-h-72 overflow-y-auto rounded-lg border border-border bg-[#0f172a] p-4 font-mono text-xs text-emerald-400"
          >
            <div className="mb-2 flex justify-between border-b border-slate-800 pb-1 text-slate-400">
              <span>WORKER_LOGS_STREAM</span>
              <span className="animate-pulse">● LIVE</span>
            </div>
            {logs.map((log) => {
              const extra = payloadVideosAdded(log.payload)
              return (
                <div key={log.id} className="mb-1 break-words">
                  <span className="text-slate-500">
                    [{new Date(log.created_at).toLocaleTimeString('pt-BR')}]
                  </span>{' '}
                  <span className={log.level === 'ERROR' ? 'text-red-400' : 'text-sky-400'}>{log.job_name}:</span>{' '}
                  <span className="text-slate-200">{log.message}</span>
                  {extra !== undefined ? (
                    <span className="text-amber-400"> (+{extra} vids)</span>
                  ) : null}
                </div>
              )
            })}
            {logs.length === 0 ? (
              <div className="text-slate-500">{t('adminDiscovery.noLogs', 'Nenhuma linha ainda.')}</div>
            ) : null}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
