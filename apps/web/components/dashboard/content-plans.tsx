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
  FileText,
  Zap,
  X,
} from 'lucide-react'
import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { 
  getContentPlans,
  getContentPlanById,
  updateContentPlanProgress,
  getContentPlanProgress,
  generateContentPlan,
  deleteContentPlan,
  type ContentPlan,
  type UserProgress,
  type ContentPlanGenerationRequest,
  type ContentPlanGenerationResponse
} from '@/lib/api/starter'
import { toast } from '@/lib/utils/toast'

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

export function ContentPlans() {
  const router = useRouter()
  const [plans, setPlans] = useState<ContentPlan[]>([])
  const [selectedPlan, setSelectedPlan] = useState<ContentPlan | null>(null)
  const [progress, setProgress] = useState<UserProgress[]>([])
  const [completionPercentage, setCompletionPercentage] = useState(0)
  
  const [loading, setLoading] = useState(true)
  const [loadingProgress, setLoadingProgress] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false)
  const [total, setTotal] = useState(0)

  useEffect(() => {
    loadPlans()
  }, [])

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
      toast.success('Progresso atualizado', {
        description: `Passo "${stepLabel(step)}" marcado como ${newStatus === 'completed' ? 'concluído' : newStatus}.`,
      })
    } catch (error) {
      toast.error('Erro ao atualizar progresso', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    }
  }

  const handleGeneratePlan = async (request: ContentPlanGenerationRequest) => {
    setGenerating(true)
    try {
      await generateContentPlan({ ...request, period_days: request.period_days ?? 7 })
      toast.success('Plano criado!', {
        description: 'Seu plano de conteúdo foi gerado com sucesso.',
      })
      await loadPlans()
    } catch (error) {
      toast.error('Erro ao gerar plano', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    } finally {
      setGenerating(false)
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
      <div className="flex items-center justify-center py-12">
        <Loader2 className="h-8 w-8 animate-spin" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Modal Confirmar Exclusão */}
      {deleteDialogOpen && selectedPlan && (
        <div
          data-slot="modal-overlay"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
          onClick={() => !deleting && setDeleteDialogOpen(false)}
          onKeyDown={(e) => e.key === 'Escape' && !deleting && setDeleteDialogOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-plan-title"
        >
          <div
            data-slot="modal-content"
            className="w-full max-w-md rounded-xl border border-border bg-surface-raised p-6 shadow-lg"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h2 id="delete-plan-title" className="text-lg font-semibold text-foreground">
                Excluir plano
              </h2>
              <button
                type="button"
                onClick={() => !deleting && setDeleteDialogOpen(false)}
                className="rounded-lg p-2 text-foreground-subtle hover:bg-accent hover:text-foreground"
                aria-label="Fechar"
              >
                <X className="size-5" />
              </button>
            </div>
            <p className="mt-2 text-sm text-foreground-subtle">
              Excluir este plano? Esta ação não pode ser desfeita.
            </p>
            <div className="mt-6 flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => !deleting && setDeleteDialogOpen(false)}
                disabled={deleting}
                className="rounded-lg border-border"
              >
                Cancelar
              </Button>
              <Button
                type="button"
                disabled={deleting}
                onClick={async () => {
                  if (!selectedPlan) return
                  setDeleting(true)
                  try {
                    await deleteContentPlan(selectedPlan.id)
                    toast.success('Plano excluído.')
                    setDeleteDialogOpen(false)
                    setSelectedPlan(null)
                    await loadPlans()
                  } catch (err) {
                    toast.error(err instanceof Error ? err.message : 'Falha ao excluir plano.')
                  } finally {
                    setDeleting(false)
                  }
                }}
                className="rounded-lg bg-destructive text-destructive-foreground hover:bg-destructive/90"
              >
                {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                Excluir
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold">Planos de Conteúdo</h2>
          <p className="text-muted-foreground">
            Gerencie seus planos de conteúdo e acompanhe o progresso
          </p>
        </div>
        <Button onClick={() => router.push('/dashboard/starter-wizard')} className="gap-2">
          <Plus className="h-4 w-4" />
          Novo Plano
        </Button>
      </div>

      {/* Plans Grid */}
      <div className="grid gap-6">
        {plans.length === 0 ? (
          <Card className="p-12 text-center">
            <FileText className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
            <h3 className="text-lg font-semibold mb-2">Nenhum plano encontrado</h3>
            <p className="text-muted-foreground mb-4">
              Comece criando seu primeiro plano de conteúdo personalizado
            </p>
            <Button onClick={() => router.push('/dashboard/starter-wizard')} className="gap-2">
              <Zap className="h-4 w-4" />
              Criar Plano com IA
            </Button>
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {plans.map((plan) => {
              const metrics = getPlanMetrics(plan)
              return (
                <Card 
                  key={plan.id} 
                  className={cn(
                    "cursor-pointer transition-all hover:shadow-md",
                    selectedPlan?.id === plan.id && "ring-2 ring-brand"
                  )}
                  onClick={() => handlePlanClick(plan)}
                >
                  <CardHeader>
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <CardTitle className="text-lg">{planTitle(plan)}</CardTitle>
                        <CardDescription className="mt-1">
                          {planDescription(plan)}
                        </CardDescription>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground">Duração</span>
                      <span className="font-medium">{plan.period_days} dias</span>
                    </div>
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div className="text-center">
                        <Eye className="h-4 w-4 mx-auto mb-1 text-blue-500" />
                        <div className="font-medium">{metrics.estimatedViews}</div>
                        <div className="text-xs text-muted-foreground">Views Est.</div>
                      </div>
                      <div className="text-center">
                        <DollarSign className="h-4 w-4 mx-auto mb-1 text-green-500" />
                        <div className="font-medium">{metrics.estimatedEarnings}</div>
                        <div className="text-xs text-muted-foreground">Receita Est.</div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        )}
      </div>

      {/* Selected Plan Detail */}
      {selectedPlan && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Target className="h-5 w-5" />
                  {planTitle(selectedPlan)}
                </CardTitle>
                <CardDescription>{planDescription(selectedPlan)}</CardDescription>
              </div>
              <div
                  className="flex items-center gap-2"
                  onClick={(e) => e.stopPropagation()}
                  role="group"
                  aria-label="Ações do plano"
                >
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    title="Criar novo plano (edição em breve)"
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
                    title="Excluir plano"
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
          </CardHeader>
          
          <CardContent className="space-y-6">
            {loadingProgress ? (
              <div className="flex items-center justify-center py-8">
                <Loader2 className="h-6 w-6 animate-spin" />
              </div>
            ) : (
              <>
                {/* Progress Overview */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">Progresso Geral</span>
                    <span className="text-sm font-bold">{completionPercentage.toFixed(1)}%</span>
                  </div>
                  <Progress value={completionPercentage} className="h-3" />
                  <div className="flex items-center justify-between text-xs text-muted-foreground">
                    <span>{progress.filter(p => p.status === 'completed').length} de {progress.length} passos</span>
                  </div>
                </div>

                {/* Steps (milestones + daily) */}
                <div className="space-y-3">
                  <h4 className="font-medium flex items-center gap-2">
                    <Calendar className="h-4 w-4" />
                    Passos do plano
                  </h4>
                  <Alert className="border-amber-500/50 bg-amber-500/10 text-amber-800 dark:text-amber-200 dark:bg-amber-500/20">
                    <AlertDescription>
                      Conclua os passos na ordem: marque o passo anterior como concluído para desbloquear o próximo.
                    </AlertDescription>
                  </Alert>
                  <div className="grid gap-2 max-h-60 overflow-y-auto">
                    {(() => {
                      const sortOrder = (step: string) => {
                        const d = step.match(/^day_(\d+)$/)
                        const m = step.match(/^milestone_(\d+)$/)
                        if (d) return [0, parseInt(d[1], 10)]
                        if (m) return [1, parseInt(m[1], 10)]
                        return [2, 0]
                      }
                      const sorted = [...progress].sort((a, b) => {
                        const [ta, na] = sortOrder(a.step)
                        const [tb, nb] = sortOrder(b.step)
                        return ta !== tb ? ta - tb : na - nb
                      })
                      return sorted.map((p, index) => {
                        const isCompleted = p.status === 'completed'
                        const isSkipped = p.status === 'skipped'
                        const previousCompleted = index === 0 || sorted[index - 1].status === 'completed'
                        const canToggle = previousCompleted
                        return (
                          <div
                            key={p.step}
                            className={cn(
                              "flex items-center justify-between p-3 rounded-lg border transition-colors",
                              isCompleted && "bg-green-50 border-green-200 dark:bg-green-900/20 dark:border-green-800",
                              isSkipped && "bg-muted border-muted opacity-70",
                              !isCompleted && !isSkipped && "bg-muted/30 border-muted",
                              !canToggle && !isCompleted && "opacity-70"
                            )}
                          >
                            <div className="flex items-center gap-3 flex-1 min-w-0">
                              <Button
                                variant="ghost"
                                size="sm"
                                disabled={!canToggle}
                                onClick={() => canToggle && handleProgressUpdate(p.step, isCompleted ? 'pending' : 'completed')}
                                className="h-8 w-8 p-0 shrink-0"
                                title={!canToggle ? 'Conclua o passo anterior primeiro' : undefined}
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
                            <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
                          </div>
                        )
                      })
                    })()}
                  </div>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
