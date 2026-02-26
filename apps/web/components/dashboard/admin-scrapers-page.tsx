'use client'

import { useState, useEffect, useRef } from 'react'
import { Play, RefreshCw, Loader2, Calendar, Clock, CheckCircle2, XCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { toast } from '@/lib/utils/toast'
import {
  getScrapersStatus,
  getScraperRuns,
  runScraperNow,
  type ScraperStatusItem,
  type ScraperRunItem,
} from '@/lib/api/admin-scrapers'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const LOG = (msg: string, data?: unknown) => {
  console.log('[AdminScrapers]', msg, data !== undefined ? data : '')
}

function formatDate(s: string | null): string {
  if (!s) return '—'
  try {
    const d = new Date(s)
    return d.toLocaleString('pt-BR')
  } catch {
    return s
  }
}

export function AdminScrapersPage() {
  useLocale()
  const [statusList, setStatusList] = useState<ScraperStatusItem[]>([])
  const [runs, setRuns] = useState<ScraperRunItem[]>([])
  const [selectedScraper, setSelectedScraper] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState<string | null>(null)
  const [lastResult, setLastResult] = useState<{ name: string; status: string; items: number; message: string } | null>(null)
  const [cooldownUntil, setCooldownUntil] = useState<number>(0)
  const [cooldownTick, setCooldownTick] = useState(0)
  const runningRef = useRef<string | null>(null)
  const lastResultRef = useRef<{ name: string; status: string } | null>(null)
  useEffect(() => {
    lastResultRef.current = lastResult ? { name: lastResult.name, status: lastResult.status } : null
  }, [lastResult])
  const now = Date.now()
  const isCooldown = cooldownUntil > now
  const cooldownSecondsLeft = isCooldown ? Math.ceil((cooldownUntil - now) / 1000) : 0
  useEffect(() => {
    if (!isCooldown) return
    const t = setInterval(() => {
      const now = Date.now()
      if (now >= cooldownUntil) setCooldownUntil(0)
      else setCooldownTick((c) => c + 1)
    }, 1000)
    return () => clearInterval(t)
  }, [cooldownUntil, isCooldown])

  const loadStatus = async () => {
    LOG('loadStatus called')
    try {
      const list = await getScrapersStatus()
      LOG('getScrapersStatus response', list.map((x) => ({ name: x.name, is_running: x.is_running })))
      setStatusList(list)
      if (list.length && !selectedScraper) setSelectedScraper(list[0].name)
      setLastResult((prev) => {
        if (!prev || prev.status !== 'already_running') return prev
        const scraper = list.find((s) => s.name === prev.name)
        if (scraper?.is_running === false) return null
        return prev
      })
      setRunning((prev) => {
        if (!prev) return prev
        const scraper = list.find((s) => s.name === prev)
        if (scraper?.is_running === false) {
          if (lastResultRef.current?.name === prev && lastResultRef.current?.status === 'already_running') {
            LOG('loadStatus: NOT clearing running (last was already_running, lock may still be held)', prev)
            return prev
          }
          LOG('loadStatus: clearing running (is_running=false)', prev)
          runningRef.current = null
          return null
        }
        return prev
      })
    } catch (e) {
      toast.error(t('adminExt.loadStatusError', 'Erro ao carregar status'), {
        description: e instanceof Error ? e.message : t('adminExt.checkAdmin', 'Verifique se você é admin.'),
      })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadStatus()
  }, [])

  useEffect(() => {
    if (!selectedScraper) return
    getScraperRuns(selectedScraper)
      .then(setRuns)
      .catch(() => setRuns([]))
  }, [selectedScraper])

  const anyRunning = statusList.some((s) => s.is_running)
  useEffect(() => {
    if (!anyRunning) return
    const t = setInterval(() => {
      loadStatus()
      if (selectedScraper) getScraperRuns(selectedScraper).then(setRuns).catch(() => setRuns([]))
    }, 5000)
    return () => clearInterval(t)
  }, [anyRunning, selectedScraper])

  const handleRunNow = async (name: string) => {
    LOG('handleRunNow called', { name, runningRef: runningRef.current })
    if (runningRef.current !== null) {
      LOG('handleRunNow BLOCKED (already running)', runningRef.current)
      return
    }
    runningRef.current = name
    setRunning(name)
    LOG('handleRunNow set running=', name)
    setLastResult(null)
    let keepDisabled = false
    try {
      const result = await runScraperNow(name)
      LOG('runScraperNow result', { status: result.status, executed: result.executed })
      if (result.status === 'already_running') keepDisabled = true
      setLastResult({
        name,
        status: result.status,
        items: result.items_collected,
        message: result.message || (result.executed ? t('adminExt.executionDone', 'Execução concluída.') : ''),
      })
      if (result.executed) {
        if (result.status === 'success') setCooldownUntil(Date.now() + 4000)
        toast.success(t('adminExt.scraperExecuted', 'Scraper executado'), {
          description: t('adminExt.scraperExecutedDesc', 'Status: {{status}}. Itens coletados: {{items}}.').replace('{{status}}', result.status).replace('{{items}}', String(result.items_collected)) + (result.status === 'success' && result.items_collected === 0 ? ' ' + t('adminExt.stubMessage', 'O scraper está em modo stub.') : ''),
        })
      } else {
        toast.info(result.status, { description: result.message })
      }
      loadStatus()
      if (selectedScraper === name) getScraperRuns(name).then(setRuns)
    } catch (e) {
      toast.error(t('adminExt.executeError', 'Erro ao executar'), { description: e instanceof Error ? e.message : t('adminExt.tryAgain', 'Tente novamente') })
    } finally {
      LOG('handleRunNow finally', { keepDisabled })
      if (!keepDisabled) {
        runningRef.current = null
        setRunning(null)
        LOG('handleRunNow cleared running')
      } else {
        LOG('handleRunNow KEPT running (button should stay disabled)')
      }
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-12">
        <Loader2 className="size-6 animate-spin text-muted-foreground" />
        <span className="text-muted-foreground">{t('admin.loading', 'Carregando...')}</span>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-end">
        <Button variant="outline" size="sm" onClick={loadStatus}>
          <RefreshCw className="mr-2 size-4" />
          {t('adminExt.refresh', 'Atualizar')}
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {statusList.map((s) => {
          const inCooldown = s.name === lastResult?.name && isCooldown
          const disabled =
            !s.enabled ||
            running !== null ||
            s.is_running ||
            (lastResult?.name === s.name && lastResult?.status === 'already_running') ||
            inCooldown
          LOG('render button', {
            scraper: s.name,
            disabled,
            why: {
              notEnabled: !s.enabled,
              runningNotNull: running !== null,
              running,
              is_running: s.is_running,
              lastResultAlready: lastResult?.name === s.name && lastResult?.status === 'already_running',
            },
          })
          return (
          <Card
            key={s.name}
            className={`flex flex-col cursor-pointer transition-colors hover:border-brand/50 ${selectedScraper === s.name ? 'ring-2 ring-brand' : ''}`}
            onClick={() => setSelectedScraper(s.name)}
          >
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">{s.name}</CardTitle>
                <div className="flex items-center gap-2">
                  {s.is_running && (
                    <Badge variant="outline" className="border-amber-500 text-amber-600 dark:text-amber-400">
                      <Loader2 className="mr-1 size-3 animate-spin" />
                      {t('adminExt.runningBadge', 'Em execução')}
                    </Badge>
                  )}
                  <Badge variant={s.enabled ? 'default' : 'secondary'}>{s.enabled ? t('adminExt.active', 'Ativo') : t('adminExt.disabled', 'Desativado')}</Badge>
                </div>
              </div>
              <CardDescription>
                {t('adminExt.intervalLastRun', 'Intervalo: {{days}} dia(s) · Última execução: {{date}}').replace('{{days}}', String(s.interval_days)).replace('{{date}}', formatDate(s.last_run_at))}
              </CardDescription>
            </CardHeader>
            <CardContent className="mt-auto pt-2" onClick={(e) => e.stopPropagation()}>
              <Button
                type="button"
                size="sm"
                onClick={(e) => {
                  e.preventDefault()
                  e.stopPropagation()
                  handleRunNow(s.name)
                }}
                disabled={disabled}
                title={
                  inCooldown 
                    ? t('adminExt.waitSeconds', 'Aguarde {{seconds}}s').replace('{{seconds}}', String(cooldownSecondsLeft))
                    : s.is_running || (lastResult?.name === s.name && lastResult?.status === 'already_running')
                      ? t('adminExt.scraperRunning', 'Scraper em execução — aguarde terminar')
                      : undefined
                }
              >
                {running === s.name ? (
                  <>
                    <Loader2 className="mr-2 size-4 animate-spin" />
                    {t('adminExt.executing', 'Executando…')}
                  </>
                ) : inCooldown ? (
                  <>{t('adminExt.waitSeconds', 'Aguarde {{seconds}}s').replace('{{seconds}}', String(cooldownSecondsLeft))}</>
                ) : s.is_running || (lastResult?.name === s.name && lastResult?.status === 'already_running') ? (
                  <>{t('adminExt.running', 'Em execução…')}</>
                ) : (
                  <>
                    <Play className="mr-2 size-4" />
                    {t('adminExt.runNow', 'Executar agora')}
                  </>
                )}
              </Button>
            </CardContent>
          </Card>
          )
        })}
      </div>

      {statusList.length === 0 && (
        <p className="text-sm text-muted-foreground">{t('admin.noScrapers', 'Nenhum scraper configurado ou sem permissão de admin.')}</p>
      )}

      {lastResult && (
        <div className="rounded-lg border border-border bg-muted/50 px-4 py-3 text-sm">
          <p className="font-medium text-foreground">{t('adminExt.lastRunNow', 'Última execução (agora)')}</p>
          <p className="mt-1 text-muted-foreground">
            <strong>{lastResult.name}</strong>: status <strong>{lastResult.status === 'success' ? t('adminExt.statusSuccess', 'sucesso') : lastResult.status === 'failed' ? t('adminExt.statusFailed', 'falha') : lastResult.status === 'skipped' ? t('adminExt.statusSkipped', 'ignorado') : lastResult.status}</strong>, {t('adminExt.itemsCount', '{{count}} itens').replace('{{count}}', String(lastResult.items))}. {lastResult.message}
          </p>
          {lastResult.status === 'success' && lastResult.items === 0 && (
            <p className="mt-2 text-xs text-muted-foreground">
              {t('adminExt.stubMessage', 'O scraper youtube_trending_scraper está em modo stub (retorna 0 itens). Quando a coleta real for implementada, os itens aparecerão aqui.')}
            </p>
          )}
          {lastResult.status === 'already_running' && (
            <p className="mt-2 text-xs text-amber-600 dark:text-amber-400">
              {t('adminExt.lockInUseMessage', 'O lock está em uso (outra execução em andamento ou lock não liberado). Espere alguns segundos e clique em "Executar agora" de novo. Se persistir, o lock expira em até 1 hora.')}
            </p>
          )}
        </div>
      )}

      {selectedScraper && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{t('adminExt.lastRuns', 'Últimas execuções –')} {selectedScraper}</CardTitle>
            <CardDescription>
              {t('adminExt.clickCardToSwitch', 'Clique em um card acima para trocar o scraper. Logs em tempo real no servidor:')}{' '}
              <code className="rounded bg-muted px-1 py-0.5 text-xs">docker compose logs -f worker_daily_scheduler</code>
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {runs.slice(0, 10).map((r) => (
                <div
                  key={r.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-muted/30 px-3 py-2 text-sm"
                >
                  <div className="flex items-center gap-2">
                    {r.status === 'success' && <CheckCircle2 className="size-4 text-green-600" />}
                    {r.status === 'failed' && <XCircle className="size-4 text-destructive" />}
                    {r.status === 'running' && <Loader2 className="size-4 animate-spin text-amber-600" />}
                    <Badge variant="outline">{r.status === 'success' ? t('adminExt.statusSuccess', 'sucesso') : r.status === 'failed' ? t('adminExt.statusFailed', 'falha') : r.status === 'skipped' ? t('adminExt.statusSkipped', 'ignorado') : r.status === 'running' ? t('adminExt.statusRunning', 'em execução') : r.status}</Badge>
                    <span className="text-muted-foreground">{formatDate(r.started_at)}</span>
                    {r.duration_sec != null && r.status !== 'running' && (
                      <span className="text-xs text-muted-foreground">({r.duration_sec}s)</span>
                    )}
                  </div>
                  <span>{t('adminExt.itemsCount', '{{count}} itens').replace('{{count}}', String(r.items_collected))}</span>
                  {r.error_message && (
                    <span className="w-full truncate text-xs text-destructive">{r.error_message}</span>
                  )}
                </div>
              ))}
              {runs.length === 0 && <p className="text-sm text-muted-foreground">{t('admin.noRuns', 'Nenhuma execução recente.')}</p>}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
