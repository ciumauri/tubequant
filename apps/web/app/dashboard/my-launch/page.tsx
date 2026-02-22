'use client'

import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import {
  getLaunchRoadmap,
  updateLaunchRoadmapTask,
  getContentPlanStatus,
  getNicheIntelligence,
  getSubnicheIntelligence,
  getContentPlanById,
  type LaunchRoadmapResponse,
  type LaunchRoadmapTask as TaskType,
} from '@/lib/api/starter'
import { translateNicheName } from '@/lib/i18n/translate'
import { Check, Circle, Loader2, Rocket, ExternalLink, Lock, Video } from 'lucide-react'
import { cn } from '@/lib/utils'
import { toast } from '@/lib/utils/toast'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'

/** Dia do plano (plan_json.days[i]) para exibir no card de execução (Dias 12-21). */
interface PlanDay {
  day: number
  topic?: string
  title?: string
  hook?: string
  script?: string[]
  cta?: string
  duration?: string
  retention_tip?: string
}

export default function MyLaunchPage() {
  const { user, isLoading } = useAuth()
  const router = useRouter()
  const [data, setData] = useState<LaunchRoadmapResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [updating, setUpdating] = useState<string | null>(null)
  const [nicheIntelligence, setNicheIntelligence] = useState<{
    rpm_benchmark?: number | null
    example_channels: Array<{ name?: string; url: string }>
  } | null>(null)
  const [nicheStatus, setNicheStatus] = useState<{ selected_niche?: string; selected_subniche?: string } | null>(null)
  const [planDays, setPlanDays] = useState<PlanDay[]>([])

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace('/login')
    }
  }, [user, isLoading, router])

  useEffect(() => {
    if (!user) return
    getLaunchRoadmap()
      .then(setData)
      .catch(() => toast.error('Erro ao carregar roadmap'))
      .finally(() => setLoading(false))
  }, [user])

  useEffect(() => {
    if (!user || !data?.content_plan_id) {
      setPlanDays([])
      return
    }
    getContentPlanById(data.content_plan_id)
      .then((plan) => {
        try {
          const parsed = JSON.parse(plan.plan_json || '{}') as { days?: PlanDay[] }
          setPlanDays(parsed.days ?? [])
        } catch {
          setPlanDays([])
        }
      })
      .catch(() => setPlanDays([]))
  }, [user, data?.content_plan_id])

  useEffect(() => {
    if (!user || !data) return
    getContentPlanStatus()
      .then((status) => {
        setNicheStatus(
          status.selected_niche || status.selected_subniche
            ? { selected_niche: status.selected_niche ?? undefined, selected_subniche: status.selected_subniche ?? undefined }
            : null
        )
        if (status.subniche_id) {
          return getSubnicheIntelligence(status.subniche_id).then((r) =>
            setNicheIntelligence({
              rpm_benchmark: r.rpm_benchmark,
              example_channels: r.example_channels ?? [],
            })
          )
        }
        if (status.niche_id) {
          return getNicheIntelligence(status.niche_id).then((r) =>
            setNicheIntelligence({
              rpm_benchmark: r.rpm_benchmark,
              example_channels: r.example_channels ?? [],
            })
          )
        }
        setNicheIntelligence(null)
      })
      .catch(() => {
        setNicheIntelligence(null)
        setNicheStatus(null)
      })
  }, [user, data])

  const handleTaskToggle = async (task: TaskType) => {
    if (task.locked) return
    const nextStatus = task.status === 'completed' ? 'pending' : 'completed'
    setUpdating(task.task_id)
    try {
      await updateLaunchRoadmapTask({ task_id: task.task_id, status: nextStatus })
      // Recarregar o roadmap para atualizar o estado "locked" das próximas tarefas
      const fresh = await getLaunchRoadmap()
      setData(fresh)
      if (nextStatus === 'completed') {
        toast.success('Tarefa concluída!', { description: 'As próximas etapas foram desbloqueadas.' })
      }
    } catch {
      toast.error('Erro ao atualizar tarefa')
    } finally {
      setUpdating(null)
    }
  }

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    )
  }

  if (!user) return null

  return (
    <DashboardShell>
      <div data-slot="my-launch-page" className="space-y-8">
        <div>
          <h1 className="text-2xl font-bold text-foreground flex items-center gap-2">
            <Rocket className="size-6 text-brand" />
            Meu Lançamento
          </h1>
          <p className="text-foreground-subtle mt-1">
            Trilha de 21 dias: Fundação (1-7) → Estratégia (8-11) → Execução (12-21). O Plano de Conteúdo é o recheio dos Dias 12-21.
          </p>
          {data?.can_generate_content_plan && (
            <Badge className="mt-2 bg-green-600/20 text-green-700 dark:text-green-400" data-slot="eligibility-badge">
              Plano de conteúdo desbloqueado
            </Badge>
          )}
        </div>

        {loading ? (
          <div className="flex justify-center py-12">
            <Loader2 className="size-8 animate-spin text-brand" />
          </div>
        ) : data ? (
          <div className="space-y-6">
            {data.phases.map((phase) => (
              <section
                key={phase.phase_id}
                data-slot="roadmap-phase"
                className="rounded-xl border border-border bg-surface-raised overflow-hidden"
              >
                <div className="flex items-center justify-between px-6 py-4 border-b border-border bg-surface">
                  <h2 className="text-lg font-semibold text-foreground">{phase.title}</h2>
                  <span className="text-sm text-foreground-subtle">Dias {phase.days_range}</span>
                </div>
                <div className="divide-y divide-border">
                  {phase.tasks.map((task) => {
                    const isDay1Niche = task.task_id === 'day_1_niche'
                    const isDay11Generate = task.task_id === 'day_11_generate_plan'
                    const isVideoExecution = task.action_type === 'video_execution'
                    const videoIndex = isVideoExecution && task.day_number >= 12 && task.day_number <= 21
                      ? task.day_number - 12
                      : -1
                    const planDay = videoIndex >= 0 && planDays[videoIndex] ? planDays[videoIndex] : null
                    const isLocked = task.locked
                    const isCompleted = task.status === 'completed'
                    return (
                      <div
                        key={task.task_id}
                        data-slot="roadmap-task"
                        className={cn(
                          'px-6 py-4 transition-colors',
                          isLocked && 'bg-muted/30 opacity-75',
                          isCompleted && 'bg-green-500/5 border-l-4 border-l-green-500'
                        )}
                      >
                        <div className="flex items-start gap-3">
                          <button
                            type="button"
                            onClick={() => !isLocked && handleTaskToggle(task)}
                            disabled={updating === task.task_id || isLocked}
                            className={cn(
                              'shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                              isLocked && 'cursor-not-allowed'
                            )}
                            aria-label={isCompleted ? 'Desmarcar' : 'Marcar como concluída'}
                          >
                            {isLocked ? (
                              <Lock className="size-5 text-muted-foreground" />
                            ) : updating === task.task_id ? (
                              <Loader2 className="size-5 animate-spin text-brand" />
                            ) : isCompleted ? (
                              <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                <Check className="size-3" />
                              </span>
                            ) : (
                              <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                            )}
                          </button>
                          <div className="min-w-0 flex-1">
                            <p className={cn('font-medium text-foreground', isCompleted && 'line-through text-foreground-subtle')}>
                              {task.title}
                            </p>
                            {task.description && !isVideoExecution && (
                              <p className="mt-0.5 text-sm text-foreground-subtle">{task.description}</p>
                            )}
                            {isVideoExecution && planDay && (
                              <div className="mt-3 rounded-xl border border-border bg-surface p-4 space-y-4">
                                <div className="flex items-center gap-2 text-brand">
                                  <Video className="size-4" />
                                  <span className="text-sm font-medium">Conteúdo do plano (Dia {task.day_number})</span>
                                </div>
                                {planDay.title && (
                                  <div>
                                    <p className="text-xs font-medium text-foreground-subtle uppercase tracking-wide">Título</p>
                                    <p className="mt-0.5 text-foreground">{planDay.title}</p>
                                  </div>
                                )}
                                {planDay.hook && (
                                  <div>
                                    <p className="text-xs font-medium text-foreground-subtle uppercase tracking-wide">Hook</p>
                                    <p className="mt-0.5 text-foreground">{planDay.hook}</p>
                                  </div>
                                )}
                                {planDay.script && planDay.script.length > 0 && (
                                  <div>
                                    <p className="text-xs font-medium text-foreground-subtle uppercase tracking-wide">Roteiro</p>
                                    <ul className="mt-0.5 list-disc list-inside space-y-1 text-sm text-foreground">
                                      {planDay.script.map((line, i) => (
                                        <li key={i}>{line}</li>
                                      ))}
                                    </ul>
                                  </div>
                                )}
                                {planDay.cta && (
                                  <p className="text-sm text-foreground-subtle italic">CTA: {planDay.cta}</p>
                                )}
                                {planDay.retention_tip && (
                                  <p className="text-xs text-foreground-subtle">Dica: {planDay.retention_tip}</p>
                                )}
                                {!isLocked && (
                                  <Button
                                    type="button"
                                    size="sm"
                                    onClick={() => handleTaskToggle(task)}
                                    disabled={updating === task.task_id}
                                  >
                                    {updating === task.task_id && <Loader2 className="size-4 animate-spin mr-1" />}
                                    {isCompleted ? 'Desmarcar postagem' : 'Marcar como postado'}
                                  </Button>
                                )}
                              </div>
                            )}
                            {isVideoExecution && !planDay && data?.content_plan_id && (
                              <p className="mt-2 text-sm text-foreground-subtle">Carregando conteúdo do plano…</p>
                            )}
                            {isVideoExecution && !data?.content_plan_id && (
                              <p className="mt-2 text-sm text-foreground-subtle">Gere seu plano no Dia 11 para ver o roteiro aqui.</p>
                            )}
                            {isDay11Generate && (
                              <div className="mt-3">
                                <Link href="/dashboard/starter-wizard">
                                  <Button type="button" size="sm">
                                    {task.action_label ?? 'Gerar meu plano de vídeos'}
                                  </Button>
                                </Link>
                                <p className="mt-1 text-xs text-foreground-subtle">
                                  O plano aparecerá nos Dias 12-21 desta trilha.
                                </p>
                              </div>
                            )}
                            {isDay1Niche && (
                              <div className="mt-3 rounded-lg border border-border bg-surface p-3 text-sm space-y-3">
                                {(nicheStatus?.selected_niche || nicheStatus?.selected_subniche) && (
                                  <p className="text-foreground">
                                    <span className="font-medium">Seu nicho:</span>{' '}
                                    {nicheStatus.selected_subniche
                                      ? `${translateNicheName(nicheStatus.selected_niche ?? '')} → ${translateNicheName(nicheStatus.selected_subniche)}`
                                      : translateNicheName(nicheStatus.selected_niche ?? '')}
                                  </p>
                                )}
                                {nicheIntelligence ? (
                                  <>
                                    {nicheIntelligence.rpm_benchmark != null && nicheIntelligence.rpm_benchmark > 0 && (
                                      <div className="text-foreground-subtle">
                                        <span className="font-medium text-foreground">RPM típico neste nicho:</span>{' '}
                                        <Badge variant="secondary">${nicheIntelligence.rpm_benchmark.toFixed(2)} / 1k views</Badge>
                                      </div>
                                    )}
                                    {nicheIntelligence.example_channels.length > 0 && (
                                      <>
                                        <p className="font-medium text-foreground">Canais de referência</p>
                                        <ul className="flex flex-wrap gap-2">
                                          {nicheIntelligence.example_channels.slice(0, 5).map((c, i) => (
                                            <li key={i}>
                                              <a
                                                href={typeof c === 'string' ? c : c.url}
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                className="inline-flex items-center gap-1 rounded bg-muted px-2 py-0.5 text-xs text-foreground hover:bg-accent"
                                              >
                                                <ExternalLink className="size-3" />
                                                {typeof c === 'object' && c.name ? c.name : `Canal ${i + 1}`}
                                              </a>
                                            </li>
                                          ))}
                                        </ul>
                                      </>
                                    )}
                                  </>
                                ) : (
                                  <>
                                    <p className="text-foreground-subtle">
                                      Para ver RPM e canais de referência do seu nicho, escolha um no Starter AI. Você também pode continuar sem nicho e voltar depois.
                                    </p>
                                    <div className="flex flex-wrap gap-2">
                                      <Link href="/dashboard/starter-wizard">
                                        <Button type="button" size="sm">
                                          Escolher meu nicho no Starter AI
                                        </Button>
                                      </Link>
                                      <Button
                                        type="button"
                                        variant="outline"
                                        size="sm"
                                        onClick={() => handleTaskToggle(task)}
                                        disabled={updating === task.task_id}
                                      >
                                        {updating === task.task_id ? (
                                          <Loader2 className="size-4 animate-spin mr-1" />
                                        ) : null}
                                        Já sei meu nicho, continuar
                                      </Button>
                                    </div>
                                  </>
                                )}
                              </div>
                            )}
                            {!isLocked &&
                              !isDay11Generate &&
                              !isVideoExecution &&
                              (task.action_label || task.action_type === 'confirm') &&
                              task.task_id !== 'day_1_niche' && (
                              <div className="mt-3">
                                {task.action_route ? (
                                  <Link href={task.action_route}>
                                    <Button type="button" variant="outline" size="sm">
                                      {task.action_label}
                                    </Button>
                                  </Link>
                                ) : task.action_url ? (
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => window.open(task.action_url, '_blank')}
                                  >
                                    {task.action_label}
                                    <ExternalLink className="ml-1 size-3.5" />
                                  </Button>
                                ) : null}
                              </div>
                            )}
                            {!isLocked && isDay1Niche && (nicheIntelligence || nicheStatus) && (
                              <div className="mt-3">
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => handleTaskToggle(task)}
                                  disabled={updating === task.task_id}
                                >
                                  {task.status === 'completed' ? 'Desfazer' : 'Confirmar meu nicho'}
                                </Button>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </div>
              </section>
            ))}
          </div>
        ) : (
          <p className="text-foreground-subtle">Não foi possível carregar o roadmap.</p>
        )}
      </div>
    </DashboardShell>
  )
}
