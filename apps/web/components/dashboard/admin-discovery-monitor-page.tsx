'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { Globe, Loader2, RefreshCw, TrendingUp, Activity, Info, Calendar, Trash2, Search, ExternalLink } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { toast } from '@/lib/utils/toast'
import {
  getAdminDiscoveryIndexCountryCounts,
  getAdminDiscoveryIndexVideos,
  getAdminDiscoveryJobLogs,
  getAdminDiscoveryTaskStatus,
  excludeAdminDiscoveryIndexVideo,
  queueAdminDiscoveryJob,
  type AdminDiscoveryIndexVideoItem,
  type AdminDiscoveryJobLogItem,
  type AdminDiscoveryQueueableJob,
  type AdminDiscoveryStatsByCountry,
} from '@/lib/api/admin-discovery-monitor'
import { YOUTUBE_REGION_ISO_CODES } from '@/lib/youtube-region-codes'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const YOUTUBE_WATCH = 'https://www.youtube.com/watch?v='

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
  const [logsError, setLogsError] = useState<string | null>(null)
  const [logsUpdatedAt, setLogsUpdatedAt] = useState<number | null>(null)
  const [loadingStats, setLoadingStats] = useState(true)
  const [queueing, setQueueing] = useState<AdminDiscoveryQueueableJob | null>(null)
  const [trackedTaskId, setTrackedTaskId] = useState<string | null>(null)
  const [celeryStatus, setCeleryStatus] = useState<{
    state: string
    ready: boolean
    error_message: string | null
  } | null>(null)
  const [longPending, setLongPending] = useState(false)
  const logBoxRef = useRef<HTMLDivElement>(null)

  const [curateCountry, setCurateCountry] = useState('BR')
  const [curateQuery, setCurateQuery] = useState('')
  const [curateVideos, setCurateVideos] = useState<AdminDiscoveryIndexVideoItem[]>([])
  const [curateHasMore, setCurateHasMore] = useState(false)
  const [curateOffset, setCurateOffset] = useState(0)
  const [curateLoading, setCurateLoading] = useState(false)
  const [excludingVideoId, setExcludingVideoId] = useState<string | null>(null)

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
      setLogsError(null)
      setLogsUpdatedAt(Date.now())
    } catch (e) {
      const msg =
        e instanceof Error ? e.message : t('adminDiscovery.logsErrorUnknown', 'Erro desconhecido')
      setLogsError(msg)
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

  useEffect(() => {
    if (!trackedTaskId) {
      setCeleryStatus(null)
      setLongPending(false)
      return
    }
    let cancelled = false
    const poll = async () => {
      try {
        const s = await getAdminDiscoveryTaskStatus(trackedTaskId)
        if (cancelled) return
        setCeleryStatus({
          state: s.state,
          ready: s.ready,
          error_message: s.error_message,
        })
        if (s.ready) {
          if (s.state === 'SUCCESS') {
            toast.success(t('adminDiscovery.celeryDone', 'Tarefa Celery concluída'), {
              description: t('adminDiscovery.celeryDoneDesc', 'A atualizar contagens e logs.'),
            })
            await Promise.all([fetchLogs(), loadStats()])
          } else if (s.state === 'FAILURE') {
            toast.error(t('adminDiscovery.celeryFailed', 'Tarefa Celery falhou'), {
              description: s.error_message || undefined,
            })
            fetchLogs()
          }
          setTrackedTaskId(null)
          setCeleryStatus(null)
          setLongPending(false)
        }
      } catch {
        /* manter polling */
      }
    }
    void poll()
    const iv = setInterval(poll, 3000)
    return () => {
      cancelled = true
      clearInterval(iv)
    }
  }, [trackedTaskId, fetchLogs, loadStats])

  useEffect(() => {
    if (!trackedTaskId || celeryStatus?.state !== 'PENDING') {
      setLongPending(false)
      return
    }
    const t = window.setTimeout(() => setLongPending(true), 14000)
    return () => window.clearTimeout(t)
  }, [trackedTaskId, celeryStatus?.state])

  const loadCurateVideos = useCallback(
    async (append: boolean) => {
      setCurateLoading(true)
      try {
        const offset = append ? curateOffset : 0
        const res = await getAdminDiscoveryIndexVideos({
          country: curateCountry || undefined,
          q: curateQuery.trim() || undefined,
          min_z_score: 0,
          limit: 48,
          offset,
        })
        setCurateVideos((prev) => (append ? [...prev, ...res.items] : res.items))
        setCurateHasMore(Boolean(res.meta?.has_more))
        setCurateOffset(offset + res.items.length)
      } catch (e) {
        toast.error(t('adminDiscovery.curateLoadError', 'Erro ao carregar vídeos'), {
          description: e instanceof Error ? e.message : undefined,
        })
      } finally {
        setCurateLoading(false)
      }
    },
    [curateCountry, curateQuery, curateOffset],
  )

  const handleExcludeVideo = async (videoId: string) => {
    const msg = t(
      'adminDiscovery.curateExcludeConfirm',
      'Remover este vídeo do índice global? Não volta pelo warm automaticamente.',
    )
    if (!window.confirm(msg)) return
    setExcludingVideoId(videoId)
    try {
      await excludeAdminDiscoveryIndexVideo(videoId)
      setCurateVideos((prev) => prev.filter((v) => v.video_id !== videoId))
      await loadStats()
      toast.success(t('adminDiscovery.curateExcluded', 'Vídeo excluído do índice'))
    } catch (e) {
      toast.error(t('adminDiscovery.curateExcludeError', 'Erro ao excluir'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setExcludingVideoId(null)
    }
  }

  const trigger = async (job: AdminDiscoveryQueueableJob) => {
    setQueueing(job)
    try {
      const out = await queueAdminDiscoveryJob(job)
      const descParts = [t('adminDiscovery.queueOkDesc', 'Os logs abaixo atualizam quando o worker executar a tarefa.')]
      if (out.task_id) descParts.push(`task_id: ${out.task_id}`)
      toast.success(t('adminDiscovery.queueOk', 'Job enfileirado'), { description: descParts.join(' ') })
      if (out.task_id) {
        setCeleryStatus(null)
        setLongPending(false)
        setTrackedTaskId(out.task_id)
      }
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

  const logsTimeLabel =
    logsUpdatedAt !== null
      ? new Date(logsUpdatedAt).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit', second: '2-digit' })
      : null

  return (
    <div data-slot="admin-discovery-monitor-page" className="flex flex-col gap-6">
      <Alert className="card-neon border border-border bg-muted/25">
        <div className="flex gap-3">
          <Info className="mt-0.5 size-5 shrink-0 text-brand" aria-hidden />
          <div className="min-w-0 space-y-2">
            <AlertTitle className="text-foreground">
              {t('adminDiscovery.introTitle', 'Como esta página se encaixa')}
            </AlertTitle>
            <AlertDescription className="space-y-2 text-muted-foreground">
              <p className="text-sm leading-relaxed">
                {t(
                  'adminDiscovery.introP1',
                  'Mostra contagens do índice global na base de dados e enfileira tarefas Celery para o servidor ingerir vídeos. Não substitui uma pesquisa no Explorador.'
                )}
              </p>
              <ul className="list-disc space-y-1.5 pl-4 text-sm leading-relaxed">
                <li>
                  {t(
                    'adminDiscovery.introLi1',
                    'O número total só sobe com vídeos novos (IDs novos); repetir os mesmos resultados só atualiza linhas.'
                  )}
                </li>
                <li>
                  {t(
                    'adminDiscovery.introLi2',
                    'É necessário um worker Celery a consumir a fila discovery e Redis acessível pela API.'
                  )}
                </li>
                <li>
                  {t(
                    'adminDiscovery.introLi3',
                    'A variável YOUTUBE_API_KEY no ambiente da API é usada pelos jobs no servidor.'
                  )}
                </li>
                <li>
                  {t(
                    'adminDiscovery.introLi4',
                    '«Job enfileirado» confirma a fila; as linhas abaixo só aparecem depois do worker executar e escrever em discovery_job_logs.'
                  )}
                </li>
              </ul>
            </AlertDescription>
          </div>
        </div>
      </Alert>

      {trackedTaskId ? (
        <Alert
          variant={longPending && celeryStatus?.state === 'PENDING' ? 'destructive' : 'default'}
          className="card-neon border border-border"
        >
          <div className="flex gap-3">
            {celeryStatus?.state === 'PENDING' && !longPending ? (
              <Loader2 className="mt-0.5 size-5 shrink-0 animate-spin text-muted-foreground" aria-hidden />
            ) : (
              <Activity className="mt-0.5 size-5 shrink-0 text-brand" aria-hidden />
            )}
            <div className="min-w-0 space-y-1.5">
              <AlertTitle className="text-foreground">
                {t('adminDiscovery.celeryBannerTitle', 'Estado da tarefa no Celery')}
              </AlertTitle>
              <AlertDescription className="space-y-2 text-muted-foreground">
                <p className="font-mono text-[11px] leading-relaxed break-all text-foreground/90">{trackedTaskId}</p>
                <p className="text-sm">
                  <span className="text-muted-foreground">{t('adminDiscovery.celeryStateLabel', 'Estado')}:</span>{' '}
                  <span className="font-semibold text-foreground">{celeryStatus?.state ?? '…'}</span>
                </p>
                {celeryStatus?.state === 'PENDING' && !longPending ? (
                  <p className="text-xs leading-relaxed">
                    {t(
                      'adminDiscovery.celeryPendingShort',
                      'PENDING = tarefa na fila Redis à espera de um worker na fila discovery.'
                    )}
                  </p>
                ) : null}
                {longPending && celeryStatus?.state === 'PENDING' ? (
                  <div className="space-y-2 text-sm leading-relaxed text-destructive-foreground">
                    <p>
                      {t(
                        'adminDiscovery.celeryPendingLong',
                        'Continua PENDING: não há worker a consumir a fila discovery (ou Redis/broker diferente do da API). Com Docker Compose na raiz do projeto, suba o serviço discovery_worker ou execute no host: celery -A app.discovery.worker.discovery_tasks worker -l info -Q discovery'
                      )}
                    </p>
                  </div>
                ) : null}
              </AlertDescription>
            </div>
          </div>
        </Alert>
      ) : null}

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
        <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-4">
          <div>
            <CardTitle className="text-base font-semibold">
              {t('adminDiscovery.curateTitle', 'Curadoria do índice')}
            </CardTitle>
            <CardDescription>
              {t(
                'adminDiscovery.curateHint',
                'Liste vídeos errados (país errado, dublagem, etc.) e exclua do índice global. Afeta todos os utilizadores.',
              )}
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="gap-2"
            disabled={curateLoading}
            onClick={() => {
              setCurateOffset(0)
              void loadCurateVideos(false)
            }}
          >
            {curateLoading ? <Loader2 className="size-4 animate-spin" /> : <Search className="size-4" />}
            {t('adminDiscovery.curateSearch', 'Carregar lista')}
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <div className="min-w-[140px] flex-1 sm:max-w-[200px]">
              <label className="mb-1 block text-xs font-medium text-muted-foreground">
                {t('adminDiscovery.curateCountry', 'País no índice')}
              </label>
              <select
                className="h-9 w-full rounded-md border border-border bg-surface px-2 text-sm"
                value={curateCountry}
                onChange={(e) => setCurateCountry(e.target.value)}
              >
                <option value="">{t('adminDiscovery.curateCountryAll', 'Todos')}</option>
                {YOUTUBE_REGION_ISO_CODES.map((code) => (
                  <option key={code} value={code}>
                    {code}
                  </option>
                ))}
              </select>
            </div>
            <div className="min-w-[200px] flex-[2]">
              <label className="mb-1 block text-xs font-medium text-muted-foreground">
                {t('adminDiscovery.curateQuery', 'Título contém')}
              </label>
              <Input
                value={curateQuery}
                onChange={(e) => setCurateQuery(e.target.value)}
                placeholder={t('adminDiscovery.curateQueryPh', 'opcional')}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    setCurateOffset(0)
                    void loadCurateVideos(false)
                  }
                }}
              />
            </div>
          </div>

          {curateVideos.length > 0 ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {curateVideos.map((v) => {
                const thumb =
                  v.thumbnail ||
                  (v.video_id ? `https://img.youtube.com/vi/${v.video_id}/mqdefault.jpg` : '')
                return (
                  <div
                    key={v.video_id}
                    className="flex flex-col overflow-hidden rounded-lg border border-border bg-surface"
                  >
                    <a
                      href={`${YOUTUBE_WATCH}${v.video_id}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="relative aspect-video bg-muted"
                    >
                      {thumb ? (
                        <img src={thumb} alt="" className="h-full w-full object-cover" referrerPolicy="no-referrer" />
                      ) : null}
                      {v.country ? (
                        <span className="absolute left-2 top-2 rounded bg-black/70 px-1.5 py-0.5 font-mono text-[10px] text-white">
                          {v.country}
                        </span>
                      ) : null}
                    </a>
                    <div className="flex flex-1 flex-col gap-2 p-2">
                      <p className="line-clamp-2 text-xs font-medium leading-snug">{v.title || v.video_id}</p>
                      <p className="truncate text-[11px] text-muted-foreground">{v.channel || v.channel_id || '—'}</p>
                      <div className="mt-auto flex gap-1.5">
                        <a
                          href={`${YOUTUBE_WATCH}${v.video_id}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex h-8 flex-1 items-center justify-center gap-1 rounded-md border border-border text-[11px] hover:bg-muted"
                        >
                          <ExternalLink className="size-3" />
                          YouTube
                        </a>
                        <Button
                          type="button"
                          variant="outline"
                          size="icon"
                          className="size-8 shrink-0 text-destructive hover:bg-destructive/10"
                          disabled={excludingVideoId === v.video_id}
                          title={t('adminDiscovery.curateExclude', 'Excluir do índice')}
                          onClick={() => void handleExcludeVideo(v.video_id)}
                        >
                          {excludingVideoId === v.video_id ? (
                            <Loader2 className="size-3.5 animate-spin" />
                          ) : (
                            <Trash2 className="size-3.5" />
                          )}
                        </Button>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              {t('adminDiscovery.curateEmpty', 'Escolha o país e carregue a lista para excluir vídeos errados.')}
            </p>
          )}

          {curateHasMore ? (
            <div className="flex justify-center">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={curateLoading}
                onClick={() => void loadCurateVideos(true)}
              >
                {curateLoading ? <Loader2 className="size-4 animate-spin" /> : null}
                {t('adminDiscovery.curateMore', 'Carregar mais')}
              </Button>
            </div>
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
        <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex min-w-0 flex-col gap-1.5">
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
            <p className="text-xs leading-relaxed text-muted-foreground">
              {t(
                'adminDiscovery.descWarm',
                'Muitas regiões e buscas amplas — consome bastante quota; use quando o worker estiver estável.'
              )}
            </p>
          </div>
          <div className="flex min-w-0 flex-col gap-1.5">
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
            <p className="text-xs leading-relaxed text-muted-foreground">
              {t(
                'adminDiscovery.descSeed',
                'Queries mais usadas na plataforma + seeds da configuração; menos abrangente que o warm.'
              )}
            </p>
          </div>
          <div className="flex min-w-0 flex-col gap-1.5 sm:col-span-2 lg:col-span-1">
            <Button
              type="button"
              variant="outline"
              className="justify-start gap-2"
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
            <p className="text-xs leading-relaxed text-muted-foreground">
              {t(
                'adminDiscovery.descRefresh',
                'Recalcula métricas / purge; sem YOUTUBE_API_KEY válida o job regista aviso e termina cedo.'
              )}
            </p>
          </div>
          <div className="flex min-w-0 flex-col gap-1.5 sm:col-span-2 lg:col-span-1">
            <Button
              type="button"
              variant="outline"
              className="justify-start gap-2"
              disabled={queueing !== null}
              onClick={() => trigger('backfill_discovery_published_at')}
            >
              {queueing === 'backfill_discovery_published_at' ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Calendar className="size-4" />
              )}
              {t('adminDiscovery.btnBackfillPublished', 'Backfill datas publicação')}
            </Button>
            <p className="text-xs leading-relaxed text-muted-foreground">
              {t(
                'adminDiscovery.descBackfillPublished',
                'Raspa published_at no índice (filtro de período na Descoberta). Não precisa de quota Data API.'
              )}
            </p>
          </div>
        </CardContent>
      </Card>

      <Card className="card-neon overflow-hidden border bg-surface-raised">
        <CardHeader className="pb-2">
          <CardTitle className="text-base font-semibold">
            {t('adminDiscovery.logTitle', 'Worker logs')}
          </CardTitle>
          <CardDescription>{t('adminDiscovery.logHint', 'Polling a cada 3s — mais recente em baixo.')}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {logsError ? (
            <Alert variant="destructive">
              <AlertTitle>{t('adminDiscovery.logsErrorTitle', 'Não foi possível carregar os logs')}</AlertTitle>
              <AlertDescription className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <span className="font-mono text-xs">{logsError}</span>
                <Button type="button" size="sm" variant="secondary" className="shrink-0" onClick={() => fetchLogs()}>
                  {t('adminDiscovery.logsRetry', 'Tentar de novo')}
                </Button>
              </AlertDescription>
            </Alert>
          ) : null}
          <div
            ref={logBoxRef}
            className="max-h-72 overflow-y-auto rounded-lg border border-border bg-[#0f172a] p-4 font-mono text-xs text-emerald-400"
          >
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-1 text-slate-400">
              <span>{t('adminDiscovery.logStreamLabel', 'Histórico (discovery_job_logs)')}</span>
              <span className="text-[10px] font-sans normal-case tracking-normal text-slate-500">
                {logsTimeLabel
                  ? `${t('adminDiscovery.logLastOkPrefix', 'Última leitura')}: ${logsTimeLabel}`
                  : t('adminDiscovery.logPolling', 'A ler…')}
              </span>
            </div>
            {logs.map((log) => {
              const extra = payloadVideosAdded(log.payload)
              return (
                <div key={log.id} className="mb-1 wrap-break-word">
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
            {logs.length === 0 && !logsError ? (
              <div className="space-y-2 text-slate-500">
                <p>{t('adminDiscovery.noLogs', 'Nenhuma linha ainda.')}</p>
                <p className="text-[11px] leading-relaxed text-slate-600">
                  {t(
                    'adminDiscovery.noLogsHint',
                    'Dispare um job acima. Se continuar vazio, confirme o worker Celery (fila discovery) e os logs da API.'
                  )}
                </p>
              </div>
            ) : null}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
