'use client'

import {
  Calendar,
  CheckCircle2,
  Circle,
  Clock,
  Play,
  Target,
  TrendingUp,
  Plus,
  Edit,
  Trash2,
  BarChart3,
  Users,
  Eye,
  DollarSign,
  Loader2,
  ChevronRight,
  ChevronDown,
  FileText,
  Zap,
  X,
  Copy,
} from 'lucide-react'
import { useState, useEffect } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Dialog, DialogHeader, DialogContent, DialogFooter } from '@/components/ui/dialog'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { 
  getContentPlans,
  getContentPlanById,
  updateContentPlanProgress,
  getContentPlanProgress,
  generateContentPlan,
  deleteContentPlan,
  generateDayVariation,
  type ContentPlan,
  type UserProgress,
  type ContentPlanGenerationRequest,
  type DayVariationResponse
} from '@/lib/api/starter'
import { toast } from '@/lib/utils/toast'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

function planTitle(plan: ContentPlan): string {
  try {
    const data = JSON.parse(plan.plan_json)
    return data.niche ? `Plano: ${data.niche}` : `Plano ${plan.period_days} dias`
  } catch {
    return `Plano ${plan.period_days} dias`
  }
}

function planDescription(plan: ContentPlan): string {
  try {
    const data = JSON.parse(plan.plan_json)
    const sub = data.subniche ? ` · ${data.subniche}` : ''
    return `${plan.period_days} dias${sub}`
  } catch {
    return `${plan.period_days} dias`
  }
}

type PlanDay = {
  day: number
  topic?: string
  title?: string
  hook?: string
  script?: string | string[]
  cta?: string
  hashtags?: string[]
  duration?: string
  publishing_time?: string
  thumbnail_prompt?: string
  retention_tips?: string[]
  retention_tip?: string
}

type PlanData = {
  daily_tasks?: string[]
  days?: PlanDay[]
  milestones?: { day: number; title: string; description: string }[]
}

function parsePlanJson(plan: ContentPlan | null): PlanData {
  if (!plan?.plan_json) return {}
  try {
    return JSON.parse(plan.plan_json) as PlanData
  } catch {
    return {}
  }
}

export function ContentPlans() {
  useLocale()
  const router = useRouter()
  const searchParams = useSearchParams()
  const [plans, setPlans] = useState<ContentPlan[]>([])
  const [selectedPlan, setSelectedPlan] = useState<ContentPlan | null>(null)
  const [progress, setProgress] = useState<UserProgress[]>([])
  const [completionPercentage, setCompletionPercentage] = useState(0)
  
  const [loading, setLoading] = useState(true)
  const [loadingProgress, setLoadingProgress] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false)
  const [expandedStep, setExpandedStep] = useState<string | null>(null)
  const [total, setTotal] = useState(0)
  // Fluxo leigo: criar novo plano direto na página (sempre 21 dias, Shorts, tempo, Gerar)
  const [showQuickCreate, setShowQuickCreate] = useState(false)
  const quickPeriod = 21
  const [quickFormat, setQuickFormat] = useState<'shorts' | 'long' | 'mixed'>('shorts')
  const [quickEffort, setQuickEffort] = useState<'15min' | '30min' | '1h'>('30min')
  const [quickMode, setQuickMode] = useState<'safe' | 'viral' | 'authority'>('viral')
  const [quickCreating, setQuickCreating] = useState(false)
  const [variationLoading, setVariationLoading] = useState(false)
  const [variationResult, setVariationResult] = useState<DayVariationResponse | null>(null)

  useEffect(() => {
    loadPlans()
  }, [])

  const openPlanId = searchParams.get('open')
  useEffect(() => {
    if (!openPlanId || plans.length === 0) return
    const plan = plans.find((p) => p.id === openPlanId)
    if (plan) setSelectedPlan(plan)
  }, [openPlanId, plans])

  useEffect(() => {
    setExpandedStep(null)
    setVariationResult(null)
  }, [selectedPlan?.id])

  useEffect(() => {
    if (!deleteDialogOpen) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !deleting) setDeleteDialogOpen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [deleteDialogOpen, deleting])

  const loadPlans = async () => {
    setLoading(true)
    try {
      const response = await getContentPlans({ limit: 50 })
      setPlans(response.plans)
      setTotal(response.total)
    } catch (error) {
      toast.error('Erro ao carregar planos', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    } finally {
      setLoading(false)
    }
  }

  const loadPlanProgress = async (planId: string) => {
    setLoadingProgress(true)
    try {
      const response = await getContentPlanProgress(planId)
      setProgress(response.progress)
      setCompletionPercentage(response.completion_rate ?? 0)
    } catch (error) {
      toast.error('Erro ao carregar progresso', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    } finally {
      setLoadingProgress(false)
    }
  }

  const handlePlanClick = async (plan: ContentPlan) => {
    setSelectedPlan(plan)
    await loadPlanProgress(plan.id)
  }

  const stepLabel = (step: string) => {
    if (step.startsWith('day_')) return step.replace('day_', 'Dia ')
    if (step.startsWith('milestone_')) return step.replace('milestone_', 'Marco ')
    return step
  }

  const handleProgressUpdate = async (step: string, newStatus: 'completed' | 'pending' | 'skipped') => {
    if (!selectedPlan) return
    try {
      const response = await updateContentPlanProgress(selectedPlan.id, { step, status: newStatus })
      setCompletionPercentage(response.completion_rate)
      setProgress(prev => prev.map(p => p.step === step ? { ...p, status: newStatus } : p))
      toast.success(t('contentPlansExt.progressUpdatedToast', 'Progresso atualizado'), {
        description: t('contentPlansExt.stepMarked', 'Passo "{{step}}" marcado como {{status}}.').replace('{{step}}', stepLabel(step)).replace('{{status}}', newStatus === 'completed' ? t('contentPlansExt.completed', 'concluído') : newStatus),
      })
    } catch (error) {
      toast.error(t('contentPlansExt.updateProgressError', 'Erro ao atualizar progresso'), {
        description: error instanceof Error ? error.message : t('contentPlansExt.tryAgainLater', 'Tente novamente mais tarde.'),
      })
    }
  }

  const handleQuickCreatePlan = async () => {
    if (plans.length === 0) return
    const first = plans[0]
    setQuickCreating(true)
    try {
      const res = await generateContentPlan({
        niche_id: first.niche_id.toString(),
        subniche_id: first.subniche_id ?? undefined,
        period_days: quickPeriod,
        format: quickFormat,
        effort: quickEffort,
        mode: quickMode,
      })
      toast.success('Plano criado!', {
        description: `Seu plano de ${quickPeriod} dias foi gerado. Título e roteiro em cada dia.`,
      })
      setShowQuickCreate(false)
      await loadPlans()
      if (res?.plan) {
        setSelectedPlan(res.plan)
        await loadPlanProgress(res.plan.id)
      }
    } catch (error) {
      toast.error('Erro ao gerar plano', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    } finally {
      setQuickCreating(false)
    }
  }

  const getPlanMetrics = (plan: ContentPlan) => {
    try {
      const planData = JSON.parse(plan.plan_json)
      return {
        estimatedViews: planData.estimated_views || 'N/A',
        estimatedEarnings: planData.estimated_earnings || 'N/A',
        targetSubscribers: planData.target_subscribers || 'N/A',
      }
    } catch {
      return {
        estimatedViews: 'N/A',
        estimatedEarnings: 'N/A',
        targetSubscribers: 'N/A',
      }
    }
  }

  if (loading) {
    return (
      <div
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-surface-raised py-16"
        data-slot="content-plans-loading"
      >
        <Loader2 className="size-8 animate-spin text-brand" />
        <p className="mt-3 text-sm text-foreground-subtle">{t('contentPlans.loadingPlans', 'Carregando planos...')}</p>
      </div>
    )
  }

  return (
    <div
      data-slot="content-plans"
      className="flex min-w-0 flex-col gap-6"
    >
      {/* Modal Confirmar Exclusão */}
      <Dialog
        open={deleteDialogOpen}
        onOpenChange={setDeleteDialogOpen}
        title={t('contentPlansExt.deletePlan', 'Excluir Plano')}
        description="Tem certeza que deseja excluir este plano?"
        preventCloseOnLoading={true}
        loading={deleting}
      >
        <DialogContent>
          <p className="text-sm text-foreground-subtle">
            Esta ação não pode ser desfeita.
          </p>
        </DialogContent>
        
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() => setDeleteDialogOpen(false)}
            disabled={deleting}
          >
            Cancelar
          </Button>
          <Button
            type="button"
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            onClick={async () => {
              if (!selectedPlan) return
              setDeleting(true)
              try {
                await deleteContentPlan(selectedPlan.id)
                toast.success(t('contentPlansExt.planDeleted', 'Plano excluído.'))
                setDeleteDialogOpen(false)
                setSelectedPlan(null)
                await loadPlans()
              } catch (err) {
                toast.error(err instanceof Error ? err.message : 'Falha ao excluir plano.')
              } finally {
                setDeleting(false)
              }
            }}
            disabled={deleting}
          >
            {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
            Excluir
          </Button>
        </DialogFooter>
      </Dialog>

      <div className="flex items-center justify-end">
        <Button
          onClick={() => (plans.length > 0 ? setShowQuickCreate((v) => !v) : router.push('/dashboard/starter-wizard'))}
          className="gap-2"
        >
          <Plus className="h-4 w-4" />
          Novo Plano
        </Button>
      </div>

      {/* Fluxo leigo: plano de 21 dias, Shorts, tempo, Gerar — tudo na mesma página */}
      {showQuickCreate && plans.length > 0 && (
        <div
          className="card-neon rounded-xl border border-brand/30 bg-primary-glow p-5 transition-all duration-300"
          data-slot="content-plans-quick-create"
        >
          <div className="flex items-center gap-2">
            <Zap className="size-5 text-brand" />
            <h3 className="font-semibold text-foreground">{t('contentPlansExt.newPlanQuick', 'Novo plano rápido')}</h3>
          </div>
          <p className="mt-1 text-sm text-foreground-subtle">
            {t('contentPlansExt.quickCreateDesc', 'Escolha o tipo de conteúdo e o tempo por dia. Você recebe o plano de 21 dias (10 dias de conteúdo com 3 vídeos por dia — título e roteiro).')}
          </p>
          <div className="mt-4 space-y-6">
            <div>
              <p className="mb-2 text-sm font-medium text-foreground">{t('contentPlansExt.planDuration', 'Duração do plano')}</p>
              <p className="text-sm text-foreground-subtle">{t('contentPlansExt.planDurationDefault', '21 dias (padrão do Starter)')}</p>
            </div>
            <div>
              <p className="mb-2 text-sm font-medium text-foreground">{t('contentPlansExt.whatContentType', 'Qual tipo de conteúdo?')}</p>
              <div className="flex flex-wrap gap-2">
                {[
                  { value: 'shorts' as const, labelKey: 'contentPlansExt.shortsEasier' },
                  { value: 'long' as const, labelKey: 'contentPlansExt.longVideos' },
                  { value: 'mixed' as const, labelKey: 'contentPlansExt.mixedShortsLong' },
                ].map(({ value, labelKey }) => (
                  <Button
                    key={value}
                    type="button"
                    variant={quickFormat === value ? 'default' : 'outline'}
                    size="sm"
                    onClick={() => setQuickFormat(value)}
                  >
                    {t(labelKey, value === 'shorts' ? 'Shorts (mais fácil)' : value === 'long' ? 'Vídeos longos' : 'Shorts + Longos')}
                  </Button>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-2 text-sm font-medium text-foreground">{t('contentPlansExt.howMuchTimePerDay', 'Quanto tempo você tem por dia?')}</p>
              <div className="flex flex-wrap gap-2">
                {[
                  { value: '15min' as const, label: '15 min' },
                  { value: '30min' as const, label: '30 min' },
                  { value: '1h' as const, label: '1 hora' },
                ].map(({ value, label }) => (
                  <Button
                    key={value}
                    type="button"
                    variant={quickEffort === value ? 'default' : 'outline'}
                    size="sm"
                    onClick={() => setQuickEffort(value)}
                  >
                    {label}
                  </Button>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-2 text-sm font-medium text-foreground">{t('contentPlansExt.planMode', 'Modo do plano')}</p>
              <div className="flex flex-wrap gap-2">
                {[
                  { value: 'safe' as const, labelKey: 'contentPlansExt.safeEasier' },
                  { value: 'viral' as const, labelKey: 'contentPlansExt.viral' },
                  { value: 'authority' as const, labelKey: 'contentPlansExt.authority' },
                ].map(({ value, labelKey }) => (
                  <Button
                    key={value}
                    type="button"
                    variant={quickMode === value ? 'default' : 'outline'}
                    size="sm"
                    onClick={() => setQuickMode(value)}
                  >
                    {t(labelKey, value === 'safe' ? 'Seguro (mais fácil)' : value === 'viral' ? 'Viral (crescer rápido)' : 'Autoridade (sólido)')}
                  </Button>
                ))}
              </div>
            </div>
            <Button
              size="lg"
              className="w-full gap-2"
              disabled={quickCreating}
              onClick={handleQuickCreatePlan}
            >
              {quickCreating ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Zap className="h-4 w-4" />
              )}
              {t('contentPlansExt.generatePlanDays', 'Gerar meu plano de {{days}} dias').replace('{{days}}', String(quickPeriod))}
            </Button>
            <p className="text-xs text-foreground-subtle">
              {t('contentPlansExt.usingSameNiche', 'Usando o mesmo nicho do seu último plano. Para trocar de nicho, use Starter AI no menu.')}
            </p>
          </div>
        </div>
      )}

      {/* Plans Grid */}
      <div className="grid gap-6">
        {plans.length === 0 ? (
          <div
            className="flex flex-col items-center justify-center rounded-xl border border-border bg-surface-raised py-16 text-center"
            data-slot="content-plans-empty"
          >
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-primary-glow text-brand">
              <FileText className="size-6" />
            </div>
            <h3 className="mt-4 font-semibold text-foreground">{t('contentPlansExt.noNicheChosen', 'Você ainda não escolheu seu nicho')}</h3>
            <p className="mt-1 max-w-sm text-sm text-foreground-subtle">
              {t('contentPlansExt.clickToStart', 'Clique aqui para começar. Depois você poderá gerar seu plano de 21 dias (10 dias com 3 vídeos por dia — título + roteiro) direto nesta página.')}
            </p>
            <Button
              onClick={() => router.push('/dashboard/starter-wizard')}
              className="mt-6 gap-2"
            >
              <Zap className="size-4" />
              {t('contentPlansExt.goToStarter', 'Ir para Starter AI')}
            </Button>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {plans.map((plan) => {
              const metrics = getPlanMetrics(plan)
              return (
                <div
                  key={plan.id}
                  role="button"
                  tabIndex={0}
                  onClick={() => handlePlanClick(plan)}
                  onKeyDown={(e) => e.key === 'Enter' && handlePlanClick(plan)}
                  className={cn(
                    'cursor-pointer rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20',
                    selectedPlan?.id === plan.id && 'ring-2 ring-brand'
                  )}
                  data-slot="content-plan-card"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <h3 className="font-semibold text-foreground">{planTitle(plan)}</h3>
                      <p className="mt-1 text-sm text-foreground-subtle">{planDescription(plan)}</p>
                    </div>
                  </div>
                  <div className="mt-4 flex items-center justify-between text-sm">
                    <span className="text-foreground-subtle">{t('contentPlansExt.duration', 'Duração')}</span>
                    <span className="font-medium text-foreground">{plan.period_days} dias</span>
                  </div>
                  <div className="mt-4 grid grid-cols-2 gap-3">
                    <div className="rounded-lg border border-border bg-surface/50 py-2 text-center">
                      <Eye className="mx-auto size-4 text-info" />
                      <div className="mt-1 font-medium text-foreground">{metrics.estimatedViews}</div>
                      <div className="text-xs text-foreground-subtle">{t('contentPlansExt.viewsEst', 'Views Est.')}</div>
                    </div>
                    <div className="rounded-lg border border-border bg-surface/50 py-2 text-center">
                      <DollarSign className="mx-auto size-4 text-success" />
                      <div className="mt-1 font-medium text-foreground">{metrics.estimatedEarnings}</div>
                      <div className="text-xs text-foreground-subtle">{t('contentPlansExt.revenueEst', 'Receita Est.')}</div>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Selected Plan Detail */}
      {selectedPlan && (
        <div
          className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300"
          data-slot="content-plan-detail"
        >
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-center gap-2">
              <Target className="size-5 text-brand" />
              <div>
                <h3 className="font-semibold text-foreground">{planTitle(selectedPlan)}</h3>
                <p className="text-sm text-foreground-subtle">{planDescription(selectedPlan)}</p>
              </div>
            </div>
              <div
                  className="flex items-center gap-2"
                  onClick={(e) => e.stopPropagation()}
                  role="group"
                  aria-label={t('contentPlans.planActionsAria', 'Ações do plano')}
                >
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    title={t('contentPlans.createPlanTitle', 'Criar novo plano (edição em breve)')}
                    onClick={(e) => {
                      e.preventDefault()
                      e.stopPropagation()
                      toast.info('Redirecionando para criar novo plano...')
                      router.push('/dashboard/starter-wizard')
                    }}
                  >
                    <Edit className="h-4 w-4" />
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={deleting}
                    title={t('contentPlansExt.deletePlanShort', 'Excluir plano')}
                    onClick={(e) => {
                      e.preventDefault()
                      e.stopPropagation()
                      if (selectedPlan) setDeleteDialogOpen(true)
                    }}
                  >
                    {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                  </Button>
                </div>
          </div>

          <div className="mt-6 space-y-6">
            {loadingProgress ? (
              <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-surface/50 py-12">
                <Loader2 className="size-6 animate-spin text-brand" />
                <p className="mt-2 text-sm text-foreground-subtle">{t('contentPlans.loadingProgress', 'Carregando progresso...')}</p>
              </div>
            ) : (
              <>
                {/* Bloco A: Dia Atual — poste isso hoje */}
                {(() => {
                  const planData = parsePlanJson(selectedPlan)
                  const planDays = planData.days ?? []
                  const completedDaySteps = new Set(
                    progress.filter(p => p.step.startsWith('day_') && p.status === 'completed').map(p => {
                      const m = p.step.match(/^day_(\d+)$/)
                      return m ? parseInt(m[1], 10) : 0
                    })
                  )
                  const currentDayNumber = planDays.find(d => !completedDaySteps.has(d.day))?.day ?? planDays[0]?.day ?? 1
                  const currentDayInfo = planDays.find(d => d.day === currentDayNumber)
                  const displayVariation = variationResult?.dayNumber === currentDayNumber ? variationResult : null
                  const titleToShow = displayVariation?.newTitle ?? currentDayInfo?.title
                  const hookToShow = displayVariation?.newHook ?? currentDayInfo?.hook
                  const scriptToShow = displayVariation?.newScript ?? currentDayInfo?.script
                  const ctaToShow = displayVariation?.newCta ?? currentDayInfo?.cta
                  const scriptStr = typeof scriptToShow === 'string' ? scriptToShow : Array.isArray(scriptToShow) ? scriptToShow.join('\n') : ''
                  if (!currentDayInfo) return null
                  return (
                    <div className="rounded-xl border border-brand/40 bg-primary-glow p-5">
                      <div className="flex items-center gap-2">
                        <Target className="size-5 text-brand" />
                        <h4 className="font-semibold text-foreground">Dia {currentDayNumber} — Poste isso hoje</h4>
                      </div>
                      <div className="mt-4 space-y-3">
                        {titleToShow && (
                          <p className="font-medium">{titleToShow}</p>
                        )}
                        {hookToShow && (
                          <p className="text-sm text-muted-foreground">{hookToShow}</p>
                        )}
                        <div className="flex flex-wrap gap-2">
                          {titleToShow && (
                            <Button
                              variant="outline"
                              size="sm"
                              className="gap-1.5"
                              onClick={() => {
                                void navigator.clipboard.writeText(titleToShow!)
                                toast.success(t('contentPlansExt.titleCopied', 'Título copiado.'))
                              }}
                            >
                              <Copy className="h-3.5 w-3.5" />
                              Copiar título
                            </Button>
                          )}
                          {scriptStr && (
                            <Button
                              variant="outline"
                              size="sm"
                              className="gap-1.5"
                              onClick={() => {
                                void navigator.clipboard.writeText(scriptStr)
                                toast.success('Roteiro copiado.')
                              }}
                            >
                              <Copy className="h-3.5 w-3.5" />
                              Copiar roteiro
                            </Button>
                          )}
                          <Button
                            variant="outline"
                            size="sm"
                            className="gap-1.5"
                            onClick={() => {
                              const step = `day_${currentDayNumber}`
                              const isDone = progress.find(p => p.step === step)?.status === 'completed'
                              handleProgressUpdate(step, isDone ? 'pending' : 'completed')
                            }}
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Marcar como feito
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            className="gap-1.5"
                            disabled={variationLoading}
                            onClick={async () => {
                              if (!selectedPlan) return
                              setVariationLoading(true)
                              setVariationResult(null)
                              try {
                                const res = await generateDayVariation(selectedPlan.id, currentDayNumber)
                                setVariationResult(res)
                                toast.success(t('contentPlansExt.variationGenerated', 'Nova versão gerada. Copie o que preferir.'))
                              } catch {
                                toast.error(t('contentPlansExt.variationFail', 'Falha ao gerar variação.'))
                              } finally {
                                setVariationLoading(false)
                              }
                            }}
                          >
                            {variationLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Zap className="h-3.5 w-3.5" />}
                            Gerar outra versão
                          </Button>
                        </div>
                        {displayVariation && (
                          <p className="text-xs text-foreground-subtle">
                            Exibindo a versão alternativa. Use os botões acima para copiar.
                          </p>
                        )}
                      </div>
                    </div>
                  )
                })()}

                {/* Progress Overview — só conta dias (Dia 1..N), não marcos */}
                {(() => {
                  const daySteps = progress.filter((p) => /^day_\d+$/.test(p.step))
                  const completedDays = daySteps.filter((p) => p.status === 'completed').length
                  const totalDays = daySteps.length || 1
                  const dayPercentage = totalDays ? (completedDays / totalDays) * 100 : 0
                  return (
                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-medium text-foreground">Progresso Geral</span>
                        <span className="text-sm font-bold text-foreground">{dayPercentage.toFixed(1)}%</span>
                      </div>
                      <Progress value={dayPercentage} className="h-3" />
                      <div className="flex items-center justify-between text-xs text-foreground-subtle">
                        <span>{completedDays} de {totalDays} dias</span>
                      </div>
                      {totalDays > 0 && (
                        <p className="text-xs text-foreground-subtle">
                          {dayPercentage >= 100
                            ? t('contentPlansExt.congratsCycle', 'Parabéns! Você completou este ciclo.')
                            : dayPercentage >= 50
                              ? 'Falta pouco para entrar no ritmo do algoritmo.'
                              : t('contentPlansExt.completeStepsOrder', 'Conclua os passos na ordem para desbloquear o próximo.')}
                        </p>
                      )}
                    </div>
                  )
                })()}

                {/* Steps — apenas Dias 1..N */}
                <div className="space-y-3">
                  <h4 className="flex items-center gap-2 font-semibold text-foreground">
                    <Calendar className="size-4 text-brand" />
                    Passos do plano
                  </h4>
                  <Alert className="border-amber-500/50 bg-amber-500/10 text-amber-800 dark:text-amber-200 dark:bg-amber-500/20">
                    <AlertDescription>
                      Conclua os passos na ordem: marque o passo anterior como concluído para desbloquear o próximo.
                    </AlertDescription>
                  </Alert>
                  <div className="grid gap-2 max-h-96 overflow-y-auto">
                    {(() => {
                      const planData = parsePlanJson(selectedPlan)
                      const planDays = planData.days ?? []
                      const milestones = planData.milestones ?? []
                      // Só exibir passos "Dia N" na lista principal (marcos foram removidos do fluxo para não confundir)
                      const dayOnlyProgress = progress.filter((p) => /^day_\d+$/.test(p.step))
                      const sorted = [...dayOnlyProgress].sort((a, b) => {
                        const na = parseInt(a.step.replace('day_', ''), 10)
                        const nb = parseInt(b.step.replace('day_', ''), 10)
                        return na - nb
                      })
                      return sorted.map((p, index) => {
                        const isCompleted = p.status === 'completed'
                        const isSkipped = p.status === 'skipped'
                        const previousCompleted = index === 0 || sorted[index - 1].status === 'completed'
                        const canToggle = previousCompleted
                        const isExpanded = expandedStep === p.step
                        const dayMatch = p.step.match(/^day_(\d+)$/)
                        const milestoneMatch = p.step.match(/^milestone_(\d+)$/)
                        const milestoneInfo = milestoneMatch
                          ? milestones.find((m) => String(m.day) === milestoneMatch[1])
                          : null
                        const dayNum = dayMatch ? parseInt(dayMatch[1], 10) : 0
                        const dayInfo = dayNum ? planDays.find((d) => d.day === dayNum) : null
                        const scriptVal = dayInfo?.script
                        const copyText = scriptVal
                          ? (Array.isArray(scriptVal) ? scriptVal.join('\n') : scriptVal)
                          : milestoneInfo
                            ? `${milestoneInfo.title}\n${milestoneInfo.description}`
                            : ''
                        return (
                          <div
                            key={p.step}
                            className={cn(
                              "rounded-lg border transition-colors",
                              isCompleted && "bg-green-50 border-green-200 dark:bg-green-900/20 dark:border-green-800",
                              isSkipped && "bg-muted border-muted opacity-70",
                              !isCompleted && !isSkipped && "bg-muted/30 border-muted",
                              !canToggle && !isCompleted && "opacity-70"
                            )}
                          >
                            <div
                              className={cn(
                                "flex items-center justify-between p-3 cursor-pointer",
                                !canToggle && !isCompleted && "cursor-not-allowed"
                              )}
                              onClick={() => {
                                if (canToggle || isCompleted) setExpandedStep(isExpanded ? null : p.step)
                              }}
                            >
                              <div className="flex items-center gap-3 flex-1 min-w-0">
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  disabled={!canToggle}
                                  onClick={(e) => {
                                    e.stopPropagation()
                                    canToggle && handleProgressUpdate(p.step, isCompleted ? 'pending' : 'completed')
                                  }}
                                  className="h-8 w-8 p-0 shrink-0"
                                  title={!canToggle ? t('contentPlansExt.completePreviousFirst', 'Conclua o passo anterior primeiro') : undefined}
                                >
                                  {isCompleted ? (
                                    <CheckCircle2 className="h-4 w-4 text-green-600" />
                                  ) : (
                                    <Circle className="h-4 w-4 text-muted-foreground" />
                                  )}
                                </Button>
                                <div className="min-w-0">
                                  <div className="font-medium">{stepLabel(p.step)}</div>
                                  <div className="text-xs text-muted-foreground capitalize">{p.status}</div>
                                  {!canToggle && !isCompleted && (
                                    <p className="text-xs text-amber-600 dark:text-amber-400 mt-1">
                                      Conclua o passo anterior primeiro para desbloquear.
                                    </p>
                                  )}
                                </div>
                              </div>
                              {isExpanded ? (
                                <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0" />
                              ) : (
                                <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
                              )}
                            </div>
                            {isExpanded && (
                              <div className="border-t border-border bg-background/50 px-3 py-3 pl-11 space-y-3">
                                {dayMatch ? (
                                  dayInfo ? (
                                    <>
                                      {dayInfo.topic && (
                                        <div>
                                          <p className="text-xs font-medium text-muted-foreground">Tema</p>
                                          <p className="text-sm font-medium">{dayInfo.topic}</p>
                                        </div>
                                      )}
                                      {dayInfo.title && (
                                        <div>
                                          <p className="text-xs font-medium text-muted-foreground">{t('contentPlansExt.title', 'Título')}</p>
                                          <p className="text-sm">{dayInfo.title}</p>
                                        </div>
                                      )}
                                      {dayInfo.hook && (
                                        <div>
                                          <p className="text-xs font-medium text-muted-foreground">Gancho (Hook)</p>
                                          <p className="text-sm">{dayInfo.hook}</p>
                                        </div>
                                      )}
                                      {dayInfo.script && (
                                        <div>
                                          <p className="text-xs font-medium text-muted-foreground">Roteiro</p>
                                          {Array.isArray(dayInfo.script) ? (
                                            <ul className="list-decimal list-inside space-y-1 text-sm bg-muted/50 rounded p-2 max-h-40 overflow-y-auto">
                                              {dayInfo.script.map((block, i) => (
                                                <li key={i}>{block}</li>
                                              ))}
                                            </ul>
                                          ) : (
                                            <pre className="text-sm whitespace-pre-wrap font-sans bg-muted/50 rounded p-2 max-h-40 overflow-y-auto">{dayInfo.script}</pre>
                                          )}
                                        </div>
                                      )}
                                      {dayInfo.cta && (
                                        <div>
                                          <p className="text-xs font-medium text-muted-foreground">CTA</p>
                                          <p className="text-sm">{dayInfo.cta}</p>
                                        </div>
                                      )}
                                      {dayInfo.hashtags && dayInfo.hashtags.length > 0 && (
                                        <div>
                                          <p className="text-xs font-medium text-muted-foreground">Tags sugeridas</p>
                                          <p className="text-sm">{dayInfo.hashtags.join(' ')}</p>
                                        </div>
                                      )}
                                      {(dayInfo.duration || dayInfo.publishing_time) && (
                                        <div className="flex gap-4 text-xs text-muted-foreground">
                                          {dayInfo.duration && <span>{t('contentPlansExt.durationLabel', 'Duração:')} {dayInfo.duration}</span>}
                                          {dayInfo.publishing_time && <span>{t('contentPlansExt.timeLabel', 'Horário:')} {dayInfo.publishing_time}</span>}
                                        </div>
                                      )}
                                      {dayInfo.thumbnail_prompt && (
                                        <div>
                                          <p className="text-xs font-medium text-muted-foreground">Prompt thumbnail</p>
                                          <p className="text-sm">{dayInfo.thumbnail_prompt}</p>
                                        </div>
                                      )}
                                      {dayInfo.retention_tips && dayInfo.retention_tips.length > 0 && (
                                        <div>
                                          <p className="text-xs font-medium text-muted-foreground">{t('contentPlansExt.retentionTips', 'Dicas de retenção')}</p>
                                          <ul className="list-disc list-inside text-sm">
                                            {dayInfo.retention_tips.map((tip, i) => (
                                              <li key={i}>{tip}</li>
                                            ))}
                                          </ul>
                                        </div>
                                      )}
                                      {copyText && (
                                        <Button
                                          variant="outline"
                                          size="sm"
                                          className="gap-1.5"
                                          onClick={(e) => {
                                            e.stopPropagation()
                                            void navigator.clipboard.writeText(copyText)
                                            toast.success('Roteiro copiado.')
                                          }}
                                        >
                                          <Copy className="h-3.5 w-3.5" />
                                          Copiar roteiro
                                        </Button>
                                      )}
                                    </>
                                  ) : (
                                    <p className="text-sm text-muted-foreground">{t('contentPlans.noContentForDay', 'Nenhum conteúdo para este dia.')}</p>
                                  )
                                ) : milestoneInfo ? (
                                  <>
                                    <p className="text-sm font-medium">{milestoneInfo.title}</p>
                                    <p className="text-sm text-muted-foreground mt-1">{milestoneInfo.description}</p>
                                    {copyText && (
                                      <Button
                                        variant="outline"
                                        size="sm"
                                        className="mt-3 gap-1.5"
                                        onClick={(e) => {
                                          e.stopPropagation()
                                          void navigator.clipboard.writeText(copyText)
                                          toast.success('Copiado.')
                                        }}
                                      >
                                        <Copy className="h-3.5 w-3.5" />
                                        Copiar
                                      </Button>
                                    )}
                                  </>
                                ) : (
                                  <p className="text-sm text-muted-foreground">{t('contentPlans.noExtraDetails', 'Nenhum detalhe adicional.')}</p>
                                )}
                              </div>
                            )}
                          </div>
                        )
                      })
                    })()}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
