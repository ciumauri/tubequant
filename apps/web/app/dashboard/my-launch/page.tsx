'use client'

import { Suspense } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import Link from 'next/link'
import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '@/lib/contexts/auth-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { LaunchSelector } from '@/components/dashboard/launch-selector'
import {
  getLaunchRoadmap,
  updateLaunchRoadmapTask,
  getChannelConfigChecklist,
  getContentPlanStatus,
  getNicheIntelligence,
  getSubnicheIntelligence,
  getContentPlanById,
  generateContentPlan,
  updatePlanDay,
  generatePlanDayIdeas,
  generatePlanDayScripts,
  resetLaunchState,
  setActiveLaunch,
  createLaunch,
  archiveLaunch,
  updateLaunch,
  getValidationProgress,
  markAlertViewed,
  generateChannelNames,
  getOutlierFavorites,
  analyzeCTR,
  generateVisualScript,
  generateThumbnail,
  LaunchLimitError,
  type LaunchRoadmapResponse,
  type LaunchRoadmapTask as TaskType,
  type ChannelConfigChecklistItem,
  type ChannelConfigChecklistSubItem,
  type LaunchLimitExceededError,
  type LaunchListItem,
  type OutlierFavoriteItem,
  type CTRAdvisorResponse,
} from '@/lib/api/starter'
import { saveKitToStorage, loadKitFromStorage } from '@/components/dashboard/kit-viral-dashboard'

/** Frase para overlay: sempre máx. 4 palavras (fonte única Meu Lançamento → Kit Viral). Nunca usar título longo. */
function toShortOverlay(text: string | undefined, maxWords = 4): string {
  if (!text || typeof text !== 'string') return 'WATCH NOW'
  const words = text.trim().toUpperCase().split(/\s+/).filter(Boolean).slice(0, maxWords)
  return words.length ? words.join(' ') : 'WATCH NOW'
}
import {
  HOOK_LABELS,
  SCRIPT_BLOCK_MARKERS,
  SCRIPT_BLOCK_CONFIG,
  parseScriptBlocks,
  type HookStyle,
} from '@/lib/hook-templates'
import { UpgradeModal } from '@/components/dashboard/upgrade-modal'
import { translateNicheName, t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'
import { listChannels, type Channel } from '@/lib/api/channels'
import { Check, Circle, Loader2, ExternalLink, Lock, Video, Users, ChevronDown, ChevronUp, Film, Image as ImageIcon, Copy, FileText } from 'lucide-react'
import { cn } from '@/lib/utils'
import { toast } from '@/lib/utils/toast'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'

/** Vídeo do dia (roteiro + dados gerados persistidos no plano). */
interface PlanDayVideo {
  title?: string
  hook?: string
  script?: string | string[]
  reference_video_title?: string
  hook_style?: string
  modeled?: boolean
  /** Guia de cenas (persistido após "Gerar guia de cenas"). */
  visual_scenes?: Array<{ scene_number?: number; description?: string; duration_seconds?: number; [k: string]: unknown }>
  /** Conceito da thumbnail (persistido após Gerar Prompt / Gerar Thumbnail). */
  thumbnail_concept?: string
  generated_image_url?: string
  generated_thumbnail_text?: string
  generated_prompt_used?: string
  thumbnail_model_used?: string
  thumbnail_tier_at_generation?: string
  [k: string]: unknown
}

/** Dia do plano (plan_json.days[i]) para exibir no card de execução (Dias 9-18). */
interface PlanDay {
  day: number
  /** 3 ideias geradas para este dia (Meu Lançamento). */
  ideas?: Array<{ title?: string; description?: string; viral_potential?: number; estimated_views?: string; difficulty?: string }>
  /** 3 roteiros (título, hook, script) + dados de kit persistidos. */
  videos?: PlanDayVideo[]
  // Legado (plano antigo com 1 roteiro por dia)
  topic?: string
  title?: string
  hook?: string
  script?: string[]
  cta?: string
  duration?: string
  retention_tip?: string
}

/** Remove HTML e markdown bruto para exibição em texto plano (evita <br>, ** literais). */
function sanitizeDisplayText(text: string | undefined): string {
  if (text == null || typeof text !== 'string') return ''
  return text
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .trim()
}

const PHASE_TITLE_KEYS: Record<string, string> = {
  choose_niche: 'dashboard.myLaunch.phaseChooseNiche',
  channel_setup: 'dashboard.myLaunch.phaseChannelSetup',
  generating_videos: 'dashboard.myLaunch.phaseGeneratingVideos',
  upload_videos: 'dashboard.myLaunch.phaseUploadVideos',
}

function getTaskTitleKey(task: { task_id: string; day_number?: number; action_type?: string }): string {
  if (task.action_type === 'video_execution' && task.day_number != null) {
    return 'dashboard.myLaunch.taskVideoGenTitle'
  }
  const keyMap: Record<string, string> = {
    day_1_niche: 'dashboard.myLaunch.taskDay1NicheTitle',
    day_2_niche: 'dashboard.myLaunch.taskDay2NicheTitle',
    day_3_channel_name: 'dashboard.myLaunch.taskDay3ChannelNameTitle',
    day_4_make_channel: 'dashboard.myLaunch.taskDay4MakeChannelTitle',
    day_5_art_logo: 'dashboard.myLaunch.taskDay5ArtLogoTitle',
    day_6_optimize: 'dashboard.myLaunch.taskDay6OptimizeTitle',
    day_7_keywords: 'dashboard.myLaunch.taskDay7KeywordsTitle',
    day_8_review: 'dashboard.myLaunch.taskDay8ReviewTitle',
    day_19_upload_private: 'dashboard.myLaunch.taskDay19UploadTitle',
    day_20_optimize_videos: 'dashboard.myLaunch.taskDay20OptimizeTitle',
    day_21_schedule: 'dashboard.myLaunch.taskDay21ScheduleTitle',
  }
  return keyMap[task.task_id] ?? ''
}

function getTaskDescKey(task: { task_id: string; day_number?: number; action_type?: string }): string {
  if (task.action_type === 'video_execution' && task.day_number != null) {
    return 'dashboard.myLaunch.taskVideoGenDesc'
  }
  const keyMap: Record<string, string> = {
    day_1_niche: 'dashboard.myLaunch.taskDay1NicheDesc',
    day_2_niche: 'dashboard.myLaunch.taskDay2NicheDesc',
    day_3_channel_name: 'dashboard.myLaunch.taskDay3ChannelNameDesc',
    day_4_make_channel: 'dashboard.myLaunch.taskDay4MakeChannelDesc',
    day_5_art_logo: 'dashboard.myLaunch.taskDay5ArtLogoDesc',
    day_6_optimize: 'dashboard.myLaunch.taskDay6OptimizeDesc',
    day_7_keywords: 'dashboard.myLaunch.taskDay7KeywordsDesc',
    day_8_review: 'dashboard.myLaunch.taskDay8ReviewDesc',
    day_19_upload_private: 'dashboard.myLaunch.taskDay19UploadDesc',
    day_20_optimize_videos: 'dashboard.myLaunch.taskDay20OptimizeDesc',
    day_21_schedule: 'dashboard.myLaunch.taskDay21ScheduleDesc',
  }
  return keyMap[task.task_id] ?? ''
}

const NICHES_TO_AVOID = [
  'Compilações',
  'Kids',
  'Meditação',
  'Motivacional Genérico',
  'Compliation',
  'Kids Content',
  'Meditation',
  'Generic Motivation',
]

function Day1ValidationStepper({
  launchId,
  validationProgress,
  onProgressChange,
  onAlertViewed,
  explorerHref,
  keywordHref,
  t,
}: {
  launchId: string
  validationProgress: { alert_viewed: boolean; searches_count: number; favorites_count: number; keyword_favorites_count?: number } | null
  onProgressChange: () => void
  onAlertViewed: () => void | Promise<void>
  explorerHref: string
  keywordHref: string
  t: (key: string, fallback: string) => string
}) {
  const alertViewed = validationProgress?.alert_viewed ?? false
  const searchesOk = (validationProgress?.keyword_favorites_count ?? 0) >= 3
  const favoritesOk = (validationProgress?.favorites_count ?? 0) >= 3

  return (
    <div className="mt-4 space-y-4 rounded-lg border border-border bg-muted/20 p-4">
      <h4 className="text-sm font-semibold text-foreground">
        {t('myLaunchExt.day1StepperTitle', 'Validação de Nicho — 3 passos')}
      </h4>
      {/* 1.1 Alerta */}
      <div className="flex items-start gap-3">
        {alertViewed ? (
          <Check className="size-5 shrink-0 text-green-600" />
        ) : (
          <Circle className="size-5 shrink-0 text-muted-foreground" />
        )}
        <div className="min-w-0 flex-1">
          <p className="font-medium text-foreground">
            {t('myLaunchExt.day1Task1Title', '1.1 Guia de Nichos Proibidos')}
          </p>
          <p className="mt-0.5 text-sm text-foreground-subtle">
            {t('myLaunchExt.day1Task1Desc', 'Evite nichos de baixo CPM:')} {NICHES_TO_AVOID.slice(0, 4).join(', ')}...
          </p>
          {!alertViewed && (
            <Button
              type="button"
              size="sm"
              className="mt-2"
              onClick={async () => {
                await onAlertViewed()
              }}
            >
              {t('myLaunchExt.markAlertViewed', 'Li e entendi')}
            </Button>
          )}
        </div>
      </div>
      {/* 1.2 Pesquisa */}
      <div className="flex items-start gap-3">
        {searchesOk ? (
          <Check className="size-5 shrink-0 text-green-600" />
        ) : (
          <Circle className="size-5 shrink-0 text-muted-foreground" />
        )}
        <div className="min-w-0 flex-1">
          <p className="font-medium text-foreground">
            {t('myLaunchExt.day1Task2Title', '1.2 Pesquisa de Keywords')}
          </p>
          <p className="mt-0.5 text-sm text-foreground-subtle">
            {t('myLaunchExt.day1Task2Desc', 'Favorite pelo menos 3 keywords no Análise de Keywords.')}{' '}
            ({validationProgress?.keyword_favorites_count ?? 0}/3).{' '}
            <button type="button" onClick={onProgressChange} className="text-brand hover:underline">
              {t('myLaunchExt.refreshProgress', 'Atualizar')}
            </button>
          </p>
          <Link href={keywordHref}>
            <Button type="button" size="sm" variant="outline" className="mt-2">
              {t('myLaunchExt.goToExplorer', 'Ir para Explorador')}
            </Button>
          </Link>
        </div>
      </div>
      {/* 1.3 Favoritos */}
      <div className="flex items-start gap-3">
        {favoritesOk ? (
          <Check className="size-5 shrink-0 text-green-600" />
        ) : (
          <Circle className="size-5 shrink-0 text-muted-foreground" />
        )}
        <div className="min-w-0 flex-1">
          <p className="font-medium text-foreground">
            {t('myLaunchExt.day1Task3Title', '1.3 Salvar Outliers')}
          </p>
          <p className="mt-0.5 text-sm text-foreground-subtle">
            {t('myLaunchExt.day1Task3Desc', 'Favorite pelo menos 3 vídeos com selo 🔥 OUTLIER.')}{' '}
            ({validationProgress?.favorites_count ?? 0}/3).{' '}
            <button type="button" onClick={onProgressChange} className="text-brand hover:underline">
              {t('myLaunchExt.refreshProgress', 'Atualizar')}
            </button>
          </p>
          <Link href={explorerHref}>
            <Button type="button" size="sm" variant="outline" className="mt-2">
              {t('myLaunchExt.goToExplorer', 'Ir para Explorador')}
            </Button>
          </Link>
        </div>
      </div>
    </div>
  )
}

function MyLaunchPageContent() {
  const { user, isLoading } = useAuth()
  useLocale() // subscreve ao locale para re-render ao trocar idioma
  const router = useRouter()
  const searchParams = useSearchParams()
  const launchIdFromUrl = searchParams.get('launch_id')
  const [data, setData] = useState<LaunchRoadmapResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [updating, setUpdating] = useState<string | null>(null)
  const [nicheIntelligence, setNicheIntelligence] = useState<{
    rpm_benchmark?: number | null
    example_channels: Array<{ name?: string; url: string }>
  } | null>(null)
  const [nicheStatus, setNicheStatus] = useState<{ selected_niche?: string; selected_subniche?: string } | null>(null)
  const [planGenerationPayload, setPlanGenerationPayload] = useState<{ nicheName: string; subnicheId?: number } | null>(null)
  const [isGeneratingPlan, setIsGeneratingPlan] = useState(false)
  const [trackedChannels, setTrackedChannels] = useState<Channel[]>([])
  const [planDays, setPlanDays] = useState<PlanDay[]>([])
  const [planDaysLoadFailed, setPlanDaysLoadFailed] = useState(false)
  const [generatingIdeasDay, setGeneratingIdeasDay] = useState<number | null>(null)
  const [generatingScriptsDay, setGeneratingScriptsDay] = useState<number | null>(null)
  const [resettingDay, setResettingDay] = useState<number | null>(null)
  const [isResettingLaunch, setIsResettingLaunch] = useState(false)
  const [createModalOpen, setCreateModalOpen] = useState(false)
  const [newLaunchName, setNewLaunchName] = useState('')
  const [newLaunchTargetMarket, setNewLaunchTargetMarket] = useState<'BR' | 'GLOBAL'>('BR')
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false)
  const [editModalOpen, setEditModalOpen] = useState(false)
  const [editLaunchName, setEditLaunchName] = useState('')
  const [editTargetMarket, setEditTargetMarket] = useState<'BR' | 'GLOBAL'>('BR')
  const [isUpdatingLaunch, setIsUpdatingLaunch] = useState(false)
  /** IDs das tarefas com card expandido (quando concluído, inicia recolhido). */
  const [expandedTasks, setExpandedTasks] = useState<Set<string>>(new Set())
  /** Checklist de configuração do canal (itens com subitens). */
  const [channelConfigChecklist, setChannelConfigChecklist] = useState<ChannelConfigChecklistItem[]>([])
  /** Itens do checklist de configuração expandidos (item_id). */
  const [expandedChannelConfigItems, setExpandedChannelConfigItems] = useState<Set<string>>(new Set())
  /** Progresso da validação Dia 1 (alert, searches, favorites). */
  const [validationProgress, setValidationProgress] = useState<{
    alert_viewed: boolean
    searches_count: number
    favorites_count: number
    keyword_favorites_count?: number
  } | null>(null)
  /** Modal de upgrade (limite de slots). */
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false)
  const [upgradeLimitInfo, setUpgradeLimitInfo] = useState<LaunchLimitExceededError | null>(null)
  /** ID do lançamento sendo arquivado. */
  const [archivingLaunchId, setArchivingLaunchId] = useState<string | null>(null)
  /** Nome do canal definido no Dia 3 — persiste em localStorage por launch. */
  const [channelName, setChannelName] = useState<string>('')
  const [channelNameSuggestions, setChannelNameSuggestions] = useState<string[]>([])
  const [isGeneratingChannelNames, setIsGeneratingChannelNames] = useState(false)

  // ── Modelagem de conteúdo (dias 9-18) ───────────────────────────────────
  /** Lista de vídeos Outlier favoritados do launch atual. */
  const [outlierFavorites, setOutlierFavorites] = useState<OutlierFavoriteItem[]>([])
  /** Mapa dayNumber → videoId selecionado como referência de modelagem. */
  const [selectedOutlierRef, setSelectedOutlierRef] = useState<Record<number, string>>({})
  /** Mapa dayNumber → estilo de gancho selecionado. */
  const [selectedHookStyle, setSelectedHookStyle] = useState<Record<number, HookStyle>>({})
  /** Mapa dayNumber → título do CTR Advisor sendo analisado. */
  const [ctrTitleDraft, setCtrTitleDraft] = useState<Record<number, string>>({})
  /** Mapa dayNumber → resultado da análise CTR. */
  const [ctrResults, setCtrResults] = useState<Record<number, CTRAdvisorResponse>>({})
  /** Mapa dayNumber → loading do CTR Advisor. */
  const [isAnalyzingCTR, setIsAnalyzingCTR] = useState<Record<number, boolean>>({})
  /** Mapa dayNumber → índice da frase curta escolhida (0, 1 ou 2) para overlay da thumb. */
  const [selectedShortThumbIndex, setSelectedShortThumbIndex] = useState<Record<number, number>>({})
  /** Loading: "day-num" quando está gerando guia de cenas para o vídeo (day, num). */
  const [generatingScenesKey, setGeneratingScenesKey] = useState<string | null>(null)
  /** Loading: "day-num" quando está gerando a imagem da thumbnail. */
  const [generatingThumbKey, setGeneratingThumbKey] = useState<string | null>(null)
  /** Loading: "day-num" quando está gerando só o prompt/conceito da thumb (etapa 1). */
  const [generatingThumbPromptKey, setGeneratingThumbPromptKey] = useState<string | null>(null)
  /** Conceito da thumb por vídeo (key: "day-num"); preenchido ao clicar em "Gerar Prompt Thumbnail"; exibe botão "Gerar a Thumbnail". */
  const [lastThumbConceptByVideo, setLastThumbConceptByVideo] = useState<Record<string, string>>({})
  const toggleTaskExpanded = (taskId: string) => {
    setExpandedTasks((prev) => {
      const next = new Set(prev)
      if (next.has(taskId)) next.delete(taskId)
      else next.add(taskId)
      return next
    })
  }

  const refreshPlanDays = async () => {
    if (!data?.content_plan_id) return
    try {
      const res = await getContentPlanById(data.content_plan_id)
      const plan = (res as { plan?: { plan_json?: string | object } }).plan ?? (res as { plan_json?: string | object })
      const raw = plan?.plan_json
      const parsed: { days?: PlanDay[] } =
        typeof raw === 'string' ? (JSON.parse(raw || '{}') as { days?: PlanDay[] }) : (typeof raw === 'object' && raw != null ? (raw as { days?: PlanDay[] }) : {})
      setPlanDays(parsed.days ?? [])
    } catch {
      setPlanDays([])
    }
  }

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace('/login')
    }
  }, [user, isLoading, router])

  const refreshRoadmap = useCallback(() => {
    if (!user) return
    setLoading(true)
    getLaunchRoadmap()
      .then(setData)
      .catch(() => toast.error(t('myLaunchExt.loadRoadmapError', 'Erro ao carregar roadmap')))
      .finally(() => setLoading(false))
  }, [user])

  useEffect(() => {
    if (!user) return
    if (launchIdFromUrl) {
      setActiveLaunch(launchIdFromUrl)
        .then(() => refreshRoadmap())
        .catch(() => refreshRoadmap())
    } else {
      refreshRoadmap()
    }
  }, [user, launchIdFromUrl, refreshRoadmap])

  const launchId = data?.launch_id ?? launchIdFromUrl

  // Carrega/salva nome do canal e sugestões da IA do localStorage, chaveado por launch
  useEffect(() => {
    if (!launchId) return
    const savedName = localStorage.getItem(`channelName_${launchId}`)
    if (savedName !== null) setChannelName(savedName)
    const savedSuggestions = localStorage.getItem(`channelNameSuggestions_${launchId}`)
    if (savedSuggestions) {
      try { setChannelNameSuggestions(JSON.parse(savedSuggestions)) } catch { /* ignore */ }
    }
  }, [launchId])

  // Carrega favoritos Outlier + restaura seleções de modelagem do localStorage
  useEffect(() => {
    if (!launchId) return
    getOutlierFavorites(launchId)
      .then(res => setOutlierFavorites(res ?? []))
      .catch(() => {})
    try {
      const savedRefs  = localStorage.getItem(`outlierRefs_${launchId}`)
      const savedHooks = localStorage.getItem(`hookStyles_${launchId}`)
      if (savedRefs)  setSelectedOutlierRef(JSON.parse(savedRefs))
      if (savedHooks) setSelectedHookStyle(JSON.parse(savedHooks))
    } catch { /* ignore */ }
  }, [launchId])

  // Restaura título selecionado do CTR e resultado da análise (mesma lógica que o Kit Viral vai exibir)
  useEffect(() => {
    if (!launchId || !planDays?.length) return
    try {
      const draft: Record<number, string> = {}
      const results: Record<number, CTRAdvisorResponse> = {}
      planDays.forEach((planDay) => {
        const day = planDay.day_number ?? planDay.day
        if (day == null) return
        const savedTitle = localStorage.getItem(`ctrSelectedTitle_${launchId}_${day}`)
        if (savedTitle?.trim()) draft[day] = savedTitle.trim()
        const savedResult = localStorage.getItem(`ctrResult_${launchId}_${day}`)
        if (savedResult) {
          try {
            results[day] = JSON.parse(savedResult) as CTRAdvisorResponse
          } catch { /* ignore */ }
        }
      })
      if (Object.keys(draft).length > 0) setCtrTitleDraft(prev => ({ ...prev, ...draft }))
      if (Object.keys(results).length > 0) setCtrResults(prev => ({ ...prev, ...results }))
    } catch { /* ignore */ }
  }, [launchId, planDays])
  const handleChannelNameChange = (value: string) => {
    setChannelName(value)
    if (launchId) localStorage.setItem(`channelName_${launchId}`, value)
  }

  const handleSelectOutlierRef = (dayNumber: number, fav: OutlierFavoriteItem) => {
    const next = { ...selectedOutlierRef }
    if (next[dayNumber] === fav.video_id) {
      delete next[dayNumber]
    } else {
      next[dayNumber] = fav.video_id
    }
    setSelectedOutlierRef(next)
    if (launchId) localStorage.setItem(`outlierRefs_${launchId}`, JSON.stringify(next))
  }

  const handleSelectHookStyle = (dayNumber: number, style: HookStyle) => {
    const next = { ...selectedHookStyle }
    if (next[dayNumber] === style) {
      delete next[dayNumber]
    } else {
      next[dayNumber] = style
    }
    setSelectedHookStyle(next)
    if (launchId) localStorage.setItem(`hookStyles_${launchId}`, JSON.stringify(next))
  }

  const handleAnalyzeCTR = async (dayNumber: number, titleFallback?: string) => {
    const title = (ctrTitleDraft[dayNumber]?.trim() || titleFallback?.trim()) || ''
    if (!title) return
    setIsAnalyzingCTR(prev => ({ ...prev, [dayNumber]: true }))
    try {
      const result = await analyzeCTR({
        title,
        niche: nicheStatus?.selected_niche ?? '',
        subniche: nicheStatus?.selected_subniche ?? undefined,
        hook_style: selectedHookStyle[dayNumber],
        reference_video_title: outlierFavorites.find(f => f.video_id === selectedOutlierRef[dayNumber])?.title ?? undefined,
      })
      setCtrResults(prev => ({ ...prev, [dayNumber]: result }))
      if (launchId) {
        try {
          localStorage.setItem(`ctrResult_${launchId}_${dayNumber}`, JSON.stringify(result))
        } catch { /* ignore */ }
      }
    } catch {
      toast.error(t('dashboard.myLaunch.ctrError', 'Erro ao analisar CTR. Verifique sua chave de API.'))
    } finally {
      setIsAnalyzingCTR(prev => ({ ...prev, [dayNumber]: false }))
    }
  }

  const handleUseCtrSuggestion = (dayNumber: number, improvedTitle: string) => {
    setCtrTitleDraft(prev => ({ ...prev, [dayNumber]: improvedTitle }))
    if (launchId) {
      try {
        localStorage.setItem(`ctrSelectedTitle_${launchId}_${dayNumber}`, improvedTitle)
      } catch { /* ignore */ }
    }
  }

  const handleLaunchSelect = (launch: LaunchListItem) => {
    setActiveLaunch(launch.id)
      .then(() => refreshRoadmap())
      .catch(() => refreshRoadmap())
  }
  useEffect(() => {
    if (!launchId) return
    getValidationProgress(launchId)
      .then(setValidationProgress)
      .catch(() => setValidationProgress(null))
  }, [launchId, data?.phases])

  const handleResetLaunchClick = () => {
    setResetConfirmOpen(true)
  }

  const handleConfirmResetLaunch = async () => {
    setIsResettingLaunch(true)
    try {
      await resetLaunchState()
      toast.success(t('myLaunchExt.resetSuccess', 'Lançamento resetado'), {
        description: t('myLaunchExt.resetSuccessDesc', 'Todas as etapas foram limpas. Você pode escolher um novo nicho no Starter AI ou criar um novo lançamento.'),
      })
      setResetConfirmOpen(false)
      setValidationProgress(null)
      refreshRoadmap()
      getChannelConfigChecklist()
        .then((r) => setChannelConfigChecklist(r.items))
        .catch(() => setChannelConfigChecklist([]))
      setPlanDays([])
      setPlanDaysLoadFailed(false)
      setNicheStatus(null)
      setNicheIntelligence(null)
      setPlanGenerationPayload(null)
    } catch (e) {
      toast.error(t('myLaunchExt.resetError', 'Erro ao resetar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setIsResettingLaunch(false)
    }
  }

  const handleCreateNewLaunch = () => {
    setNewLaunchName('')
    setCreateModalOpen(true)
  }

  const handleEditLaunch = () => {
    setEditLaunchName(data?.launch_name || '')
    setEditTargetMarket((data?.target_market === 'GLOBAL' ? 'GLOBAL' : 'BR') as 'BR' | 'GLOBAL')
    setEditModalOpen(true)
  }

  const handleConfirmEditLaunch = async () => {
    if (!data?.launch_id) return
    setIsUpdatingLaunch(true)
    try {
      const scriptLocale = editTargetMarket === 'GLOBAL' ? 'en-US' : 'pt-BR'
      await updateLaunch(data.launch_id, {
        name: editLaunchName.trim() || undefined,
        target_market: editTargetMarket,
        script_locale: scriptLocale,
      })
      const fresh = await getLaunchRoadmap()
      setData(fresh)
      toast.success(t('myLaunchExt.launchUpdated', 'Lançamento atualizado!'))
      setEditModalOpen(false)
    } catch (e) {
      toast.error(t('myLaunchExt.updateError', 'Erro ao atualizar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setIsUpdatingLaunch(false)
    }
  }

  const handleConfirmCreateNewLaunch = async () => {
    setIsResettingLaunch(true)
    try {
      const newLaunch = await createLaunch({
        name: newLaunchName.trim() || undefined,
        target_market: newLaunchTargetMarket,
        script_locale: newLaunchTargetMarket === 'GLOBAL' ? 'en-US' : 'pt-BR',
      })
      toast.success(t('myLaunchExt.launchCreated', 'Lançamento criado!'))
      setCreateModalOpen(false)
      router.push(`/dashboard/my-launch?launch_id=${newLaunch.id}`)
    } catch (e) {
      if (e instanceof LaunchLimitError) {
        setCreateModalOpen(false)
        setUpgradeLimitInfo(e.info)
        setUpgradeModalOpen(true)
        return
      }
      toast.error(t('myLaunchExt.createError', 'Erro ao criar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setIsResettingLaunch(false)
    }
  }

  const handleArchiveLaunch = async (launchId: string) => {
    setArchivingLaunchId(launchId)
    try {
      await archiveLaunch(launchId)
      toast.success(t('myLaunchExt.launchArchived', 'Lançamento arquivado'), {
        description: t('myLaunchExt.launchArchivedDesc', 'O slot foi liberado. Podes criar um novo lançamento.'),
      })
      refreshRoadmap()
    } catch (e) {
      toast.error(t('myLaunchExt.archiveError', 'Erro ao arquivar'), {
        description: e instanceof Error ? e.message : undefined,
      })
    } finally {
      setArchivingLaunchId(null)
    }
  }

  useEffect(() => {
    if (!user) return
    getChannelConfigChecklist()
      .then((r) => setChannelConfigChecklist(r.items))
      .catch(() => setChannelConfigChecklist([]))
  }, [user])

  useEffect(() => {
    if (!user) return
    listChannels()
      .then(setTrackedChannels)
      .catch(() => setTrackedChannels([]))
  }, [user])

  useEffect(() => {
    if (!user || !data?.content_plan_id) {
      setPlanDays([])
      setPlanDaysLoadFailed(false)
      return
    }
    setPlanDaysLoadFailed(false)
    getContentPlanById(data.content_plan_id)
      .then((res) => {
        const plan = (res as { plan?: { plan_json?: string | object } }).plan ?? (res as { plan_json?: string | object })
        const raw = plan?.plan_json
        try {
          const parsed: { days?: PlanDay[] } =
            typeof raw === 'string' ? (JSON.parse(raw || '{}') as { days?: PlanDay[] }) : (typeof raw === 'object' && raw != null ? (raw as { days?: PlanDay[] }) : {})
          const days = parsed.days ?? []
          setPlanDays(days)
          setPlanDaysLoadFailed(days.length === 0)
        } catch {
          setPlanDays([])
          setPlanDaysLoadFailed(true)
        }
      })
      .catch(() => {
        setPlanDays([])
        setPlanDaysLoadFailed(true)
      })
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
        if (status.niche_id && status.selected_niche) {
          setPlanGenerationPayload({
            nicheName: status.selected_niche,
            subnicheId: status.subniche_id,
          })
        } else {
          setPlanGenerationPayload(null)
        }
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
        setPlanGenerationPayload(null)
      })
  }, [user, data])

  const handleGeneratePlan = async () => {
    if (!planGenerationPayload || isGeneratingPlan) return
    setIsGeneratingPlan(true)
    try {
      await generateContentPlan({
        niche_id: planGenerationPayload.nicheName,
        subniche_id: planGenerationPayload.subnicheId,
        period_days: 21,
      })
      const fresh = await getLaunchRoadmap()
      setData(fresh)
      toast.success(t('dashboard.myLaunch.recordingPhaseStarted', 'Fase de gravação iniciada!'), { description: t('dashboard.myLaunch.recordingPhaseDescription', 'Gere ideias por dia nos Dias 9-18 (cada dia desbloqueia ao marcar o anterior).') })
      if (fresh.content_plan_id) {
        const res = await getContentPlanById(fresh.content_plan_id)
        const plan = (res as { plan?: { plan_json?: string | object } }).plan ?? (res as { plan_json?: string | object })
        const raw = plan?.plan_json
        try {
          const parsed: { days?: PlanDay[] } =
            typeof raw === 'string' ? (JSON.parse(raw || '{}') as { days?: PlanDay[] }) : (typeof raw === 'object' && raw != null ? (raw as { days?: PlanDay[] }) : {})
          setPlanDays(parsed.days ?? [])
        } catch {
          setPlanDays([])
        }
      }
    } catch (err) {
      toast.error(t('myLaunchExt.generatePlanError', 'Erro ao gerar plano'), {
        description: err instanceof Error ? err.message : 'Tente novamente.',
      })
    } finally {
      setIsGeneratingPlan(false)
    }
  }

  const handleTaskToggle = async (task: TaskType) => {
    if (task.locked) return
    const nextStatus = task.status === 'completed' ? 'pending' : 'completed'
    setUpdating(task.task_id)
    try {
      await updateLaunchRoadmapTask({ task_id: task.task_id, status: nextStatus })
      if (nextStatus === 'completed') {
        setExpandedTasks((prev) => {
          const next = new Set(prev)
          next.delete(task.task_id)
          return next
        })
      }
      const fresh = await getLaunchRoadmap()
      setData(fresh)
      if (nextStatus === 'completed') {
        toast.success(t('dashboard.myLaunch.taskCompleted', 'Tarefa concluída!'), { description: t('dashboard.myLaunch.nextStepsUnlocked', 'As próximas etapas foram desbloqueadas.') })
      }
    } catch {
      toast.error(t('dashboard.myLaunch.taskUpdateError', 'Erro ao atualizar tarefa'))
    } finally {
      setUpdating(null)
    }
  }

  const handleChannelConfigToggle = async (taskId: string, currentStatus: string) => {
    const nextStatus = currentStatus === 'completed' ? 'pending' : 'completed'
    setUpdating(taskId)
    try {
      await updateLaunchRoadmapTask({ task_id: taskId, status: nextStatus })
      const fresh = await getChannelConfigChecklist()
      setChannelConfigChecklist(fresh.items)
    } catch (err) {
      const message = err instanceof Error ? err.message : t('dashboard.myLaunch.checklistUpdateError', 'Erro ao atualizar checklist')
      toast.error(t('dashboard.myLaunch.checklistUpdateError', 'Erro ao atualizar checklist'), { description: message })
    } finally {
      setUpdating(null)
    }
  }

  const toggleChannelConfigItemExpanded = (itemId: string) => {
    setExpandedChannelConfigItems((prev) => {
      const next = new Set(prev)
      if (next.has(itemId)) next.delete(itemId)
      else next.add(itemId)
      return next
    })
  }

  const _getModelingContext = (dayNumber: number) => {
    const videoId = selectedOutlierRef[dayNumber]
    const fav = outlierFavorites.find(f => f.video_id === videoId)
    if (!fav) return undefined
    return {
      reference_video_id: fav.video_id,
      reference_video_title: fav.title ?? undefined,
      hook_style: selectedHookStyle[dayNumber],
    }
  }

  const handleGenerateDayIdeas = async (dayNumber: number) => {
    if (!data?.content_plan_id || generatingIdeasDay !== null) return
    setGeneratingIdeasDay(dayNumber)
    try {
      const modeling = _getModelingContext(dayNumber)
      await generatePlanDayIdeas(data.content_plan_id, dayNumber, modeling)
      await refreshPlanDays()
      const msg = modeling
        ? t('dashboard.myLaunch.ideasGeneratedModeled', 'Ideias modeladas geradas!')
        : t('dashboard.myLaunch.ideasGenerated', 'Ideias geradas!')
      toast.success(msg, { description: t('dashboard.myLaunch.ideasGeneratedDesc', 'Agora você pode gerar os roteiros do dia.') })
    } catch (e) {
      toast.error(t('myLaunchExt.generateIdeasError', 'Erro ao gerar ideias'), { description: e instanceof Error ? e.message : undefined })
    } finally {
      setGeneratingIdeasDay(null)
    }
  }

  const handleGenerateDayScripts = async (dayNumber: number, remodelHookStyle?: HookStyle) => {
    if (!data?.content_plan_id || generatingScriptsDay !== null) return
    setGeneratingScriptsDay(dayNumber)
    try {
      let modeling = _getModelingContext(dayNumber)
      if (modeling && remodelHookStyle) {
        modeling = { ...modeling, hook_style: remodelHookStyle }
      }
      await generatePlanDayScripts(data.content_plan_id, dayNumber, modeling)
      await refreshPlanDays()
      const msg = modeling
        ? t('dashboard.myLaunch.scriptsGeneratedModeled', 'Roteiros modelados gerados!')
        : t('dashboard.myLaunch.scriptsGenerated', 'Roteiros gerados!')
      toast.success(msg, { description: t('dashboard.myLaunch.scriptsGeneratedDesc', 'Marque o dia como postado para desbloquear o próximo.') })
    } catch (e) {
      toast.error(t('myLaunchExt.generateScriptsError', 'Erro ao gerar roteiros'), { description: e instanceof Error ? e.message : undefined })
    } finally {
      setGeneratingScriptsDay(null)
    }
  }

  const handleResetDay = async (dayNumber: number) => {
    if (!data?.content_plan_id || resettingDay !== null) return
    setResettingDay(dayNumber)
    try {
      await updatePlanDay(data.content_plan_id, dayNumber, { ideas: [], videos: [] })
      await refreshPlanDays()
      toast.success(t('dashboard.myLaunch.dayCleared', 'Dia limpo.'), { description: t('dashboard.myLaunch.dayClearedDesc', 'Ideias e roteiros foram removidos. Gere novas ideias quando quiser.') })
    } catch (e) {
      toast.error(t('myLaunchExt.resetDayError', 'Erro ao resetar dia'), { description: e instanceof Error ? e.message : undefined })
    } finally {
      setResettingDay(null)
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
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <LaunchSelector
              currentLaunchId={launchId}
              onSelect={handleLaunchSelect}
              currentLaunchDisplay={data ? { name: data.launch_name ?? '', target_market: data.target_market ?? 'BR' } : undefined}
            />
            {data?.can_generate_content_plan && (
              <Badge className="bg-green-600/20 text-green-700 dark:text-green-400" data-slot="eligibility-badge">
                {t('dashboard.myLaunch.contentPlanUnlocked', 'Plano de conteúdo desbloqueado')}
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-2">
            {data?.launch_id && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleEditLaunch}
                disabled={loading || isUpdatingLaunch}
              >
                {t('myLaunchExt.editLaunch', 'Editar lançamento')}
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleResetLaunchClick}
              disabled={isResettingLaunch || loading}
            >
              {isResettingLaunch ? <Loader2 className="size-4 animate-spin mr-1" /> : null}
              {t('myLaunchExt.resetLaunch', 'Resetar lançamento')}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleCreateNewLaunch}
              disabled={isResettingLaunch || loading}
            >
              {isResettingLaunch ? <Loader2 className="size-4 animate-spin mr-1" /> : null}
              {t('myLaunchExt.createNewLaunch', 'Criar novo lançamento')}
            </Button>
          </div>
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
                  <h2 className="text-lg font-semibold text-foreground">{t(PHASE_TITLE_KEYS[phase.phase_id] ?? '', phase.title)}</h2>
                  <span className="text-sm text-foreground-subtle">{t('dashboard.myLaunch.days', 'Dias')} {phase.days_range}</span>
                </div>
                <div className="divide-y divide-border">
                  {phase.phase_id === 'channel_setup' && channelConfigChecklist.length > 0 && channelConfigChecklist[0]?.item_id === 'google_account' && (() => {
                    const item = channelConfigChecklist[0]
                    const isCompleted = item.status === 'completed'
                    const isGoogleExpanded = expandedChannelConfigItems.has('google_account')
                    const day3Task = data?.phases?.flatMap((p) => p.tasks).find((t) => t.task_id === 'day_3_channel_name')
                    const isGoogleLocked = !day3Task || day3Task.status !== 'completed'
                    return (
                      <div
                        data-slot="roadmap-task"
                        className={cn(
                          'px-6 py-4 transition-colors',
                          isGoogleLocked && 'bg-muted/30 opacity-75',
                          isCompleted && 'bg-green-500/5 border-l-4 border-l-green-500'
                        )}
                      >
                        <div className="flex items-start gap-3">
                          <button
                            type="button"
                            onClick={() =>
                              !isGoogleLocked && item.task_id && !(updating === item.task_id) && handleChannelConfigToggle(item.task_id, item.status ?? 'pending')
                            }
                            disabled={isGoogleLocked || !item.task_id || updating === item.task_id}
                            className={cn(
                              'shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                              isGoogleLocked && 'cursor-not-allowed'
                            )}
                            aria-label={isCompleted ? t('dashboard.myLaunch.unmark', 'Desmarcar') : t('dashboard.myLaunch.markAsCompleted', 'Marcar como concluída')}
                          >
                            {isGoogleLocked ? (
                              <Lock className="size-5 text-muted-foreground" />
                            ) : item.task_id && updating === item.task_id ? (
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
                            <div className="flex items-center justify-between gap-2">
                              <p className={cn('font-medium text-foreground', isCompleted && 'line-through text-foreground-subtle')}>
                                {t('dashboard.myLaunch.firstStepGoogle', 'Primeiro passo: conta Google')}
                              </p>
                              {isCompleted && (
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  className="shrink-0 text-muted-foreground hover:text-foreground h-8"
                                  onClick={() => toggleChannelConfigItemExpanded('google_account')}
                                >
                                  {isGoogleExpanded ? (
                                    <>{t('common.collapse', 'Recolher')} <ChevronUp className="ml-1 size-4" /></>
                                  ) : (
                                    <>{t('common.expand', 'Expandir')} <ChevronDown className="ml-1 size-4" /></>
                                  )}
                                </Button>
                              )}
                            </div>
                            {isGoogleLocked && (
                              <p className="mt-1 text-sm text-muted-foreground">{t('dashboard.myLaunch.completePreviousToUnlock', 'Conclua a tarefa anterior para desbloquear.')}</p>
                            )}
                            {!isGoogleLocked && (!isCompleted || isGoogleExpanded) && (
                              <>
                                <p className="mt-0.5 text-sm text-foreground-subtle">
                                  {t('dashboard.myLaunch.firstStepGoogleDescription', 'Crie ou use uma conta Google segura antes de criar o canal.')}
                                </p>
                                <div className="mt-4 rounded-lg border border-border bg-muted/20 p-4">
                                  <h4 className="text-sm font-semibold text-foreground mb-2 flex items-center gap-2">
                                    <Check className="size-4 text-brand" />
                                    {t('dashboard.myLaunch.channelConfigChecklistTitle', 'Checklist de configuração do canal')}
                                  </h4>
                                  <p className="text-xs text-foreground-subtle mb-3">
                                    {t('dashboard.myLaunch.channelConfigChecklistHint', 'Marque cada item conforme for concluindo.')}
                                  </p>
                                  <ul className="space-y-2">
                                    {item.sub_items.map((sub: ChannelConfigChecklistSubItem) => {
                                      const isSubCompleted = sub.status === 'completed'
                                      return (
                                        <li key={sub.task_id} className="rounded-lg border border-border bg-surface p-3">
                                          <div className="flex items-center gap-2">
                                            <button
                                              type="button"
                                              onClick={() => !isGoogleLocked && !(updating === sub.task_id) && handleChannelConfigToggle(sub.task_id, sub.status)}
                                              disabled={isGoogleLocked || updating === sub.task_id}
                                              className="shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                              aria-label={isSubCompleted ? t('dashboard.myLaunch.unmark', 'Desmarcar') : t('dashboard.myLaunch.markAsDone', 'Marcar como concluído')}
                                            >
                                              {updating === sub.task_id ? (
                                                <Loader2 className="size-5 animate-spin text-brand" />
                                              ) : isSubCompleted ? (
                                                <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                                  <Check className="size-3" />
                                                </span>
                                              ) : (
                                                <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                                              )}
                                            </button>
                                            <span className={cn('text-sm font-medium', isSubCompleted && 'text-foreground-subtle line-through')}>
                                              {sub.title}
                                            </span>
                                          </div>
                                        </li>
                                      )
                                    })}
                                  </ul>
                                </div>
                              </>
                            )}
                          </div>
                        </div>
                      </div>
                    )
                  })()}
                  {phase.phase_id === 'generating_videos' &&
                    data &&
                    !data.content_plan_id &&
                    data.can_generate_content_plan &&
                    planGenerationPayload && (
                    <div className="px-6 py-4 bg-primary-glow/30 border-b border-border">
                      <p className="text-sm text-foreground mb-2">
                        {t('dashboard.myLaunch.createPlanPrompt', 'Crie seu plano para gerar ideias e roteiros por dia nos próximos 10 dias (cada dia desbloqueia ao marcar o anterior).')}
                      </p>
                      <Button
                        type="button"
                        size="sm"
                        onClick={handleGeneratePlan}
                        disabled={isGeneratingPlan}
                      >
                        {isGeneratingPlan ? (
                          <>
                            <Loader2 className="size-4 animate-spin mr-1" />
                            {t('dashboard.myLaunch.creatingPlan', 'Criando…')}
                          </>
                        ) : (
                          t('dashboard.myLaunch.createMyPlan', 'Criar meu plano')
                        )}
                      </Button>
                    </div>
                  )}
                  {phase.tasks.map((task) => {
                    const isDay1Niche = task.task_id === 'day_1_niche'
                    const isDay2Niche = task.task_id === 'day_2_niche'
                    const isDay6Channels = task.task_id === 'day_6_optimize'
                    const isVideoExecution = task.action_type === 'video_execution'
                    const videoIndex = isVideoExecution && task.day_number >= 9 && task.day_number <= 18
                      ? task.day_number - 9
                      : -1
                    // Índice fixo: dia 9 = planDays[0], dia 10 = planDays[1], etc. Garante que dia 1 e dia 2 mostrem seus dados.
                    const rawDay = videoIndex >= 0 ? planDays[videoIndex] : undefined
                    const planDay = videoIndex >= 0
                      ? (rawDay != null
                          ? { ...rawDay, day: rawDay.day ?? task.day_number, ideas: rawDay.ideas ?? [], videos: rawDay.videos ?? [] }
                          : ({ day: task.day_number, ideas: [], videos: [] } as PlanDay))
                      : null
                    const isLocked = task.locked
                    const isCompleted = task.status === 'completed'
                    const canCompleteVideoDay =
                      isVideoExecution && planDay != null
                        ? (planDay.ideas?.length ?? 0) >= 3 && (planDay.videos?.length ?? 0) >= 3
                        : true
                    const vp = validationProgress
                    const canCompleteDay1 =
                      isDay1Niche &&
                      (vp?.alert_viewed ?? false) &&
                      (vp?.keyword_favorites_count ?? 0) >= 3 &&
                      (vp?.favorites_count ?? 0) >= 3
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
                            disabled={
                              updating === task.task_id ||
                              isLocked ||
                              (isVideoExecution && !isCompleted && !canCompleteVideoDay) ||
                              (isDay1Niche && !isCompleted && !canCompleteDay1)
                            }
                            className={cn(
                              'shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                              (isLocked ||
                                (isVideoExecution && !isCompleted && !canCompleteVideoDay) ||
                                (isDay1Niche && !isCompleted && !canCompleteDay1)) &&
                              'cursor-not-allowed'
                            )}
aria-label={isCompleted ? t('dashboard.myLaunch.unmark', 'Desmarcar') : t('dashboard.myLaunch.markAsCompleted', 'Marcar como concluída')}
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
                            <div className="flex items-center justify-between gap-2">
                              <p className={cn('font-medium text-foreground', isCompleted && 'line-through text-foreground-subtle')}>
                                {task.action_type === 'video_execution' && task.day_number != null
                                  ? t(getTaskTitleKey(task), task.title).replace('{{day}}', String(task.day_number - 8))
                                  : t(getTaskTitleKey(task), task.title)}
                              </p>
                              {isVideoExecution && !isCompleted && !canCompleteVideoDay && !isLocked && (
                                <span className="text-xs text-muted-foreground shrink-0">{t('dashboard.myLaunch.generateIdeasToAdvance', 'Gere ideias e roteiros para avançar')}</span>
                              )}
                              {isCompleted && !isLocked && (
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  className="shrink-0 text-muted-foreground hover:text-foreground h-8"
                                  onClick={() => toggleTaskExpanded(task.task_id)}
                                >
                                  {expandedTasks.has(task.task_id) ? (
                                    <>{t('common.collapse', 'Recolher')} <ChevronUp className="ml-1 size-4" /></>
                                  ) : (
                                    <>{t('common.expand', 'Expandir')} <ChevronDown className="ml-1 size-4" /></>
                                  )}
                                </Button>
                              )}
                            </div>
                            {isLocked && (
                              <p className="mt-1 text-sm text-muted-foreground">{t('dashboard.myLaunch.completePreviousToUnlock', 'Conclua a tarefa anterior para desbloquear.')}</p>
                            )}
                            {!isLocked && (!isCompleted || expandedTasks.has(task.task_id)) && (
                            <>
                            {task.description && !isVideoExecution && (
                              <p className="mt-0.5 text-sm text-foreground-subtle">{t(getTaskDescKey(task), task.description)}</p>
                            )}
                            {isDay1Niche && !isLocked && (
                              <Day1ValidationStepper
                                launchId={launchId ?? ''}
                                validationProgress={validationProgress}
                                onProgressChange={() => launchId && getValidationProgress(launchId).then(setValidationProgress)}
                                onAlertViewed={async () => {
                                  if (launchId) {
                                    await markAlertViewed(launchId)
                                    setValidationProgress((p) => (p ? { ...p, alert_viewed: true } : null))
                                  }
                                }}
                                keywordHref={launchId ? `/dashboard/keyword-analyzer?launch_id=${launchId}` : '/dashboard/keyword-analyzer'}
                                explorerHref={launchId ? `/dashboard/videos?launch_id=${launchId}` : '/dashboard/videos'}
                                t={t}
                              />
                            )}
                            {task.task_id === 'day_3_channel_name' && !isLocked && (
                              <div className="mt-3 space-y-2">
                                <label className="block text-xs font-medium text-foreground">
                                  {t('dashboard.myLaunch.channelNameLabel', 'Nome do canal')}
                                </label>
                                <input
                                  type="text"
                                  value={channelName}
                                  onChange={(e) => handleChannelNameChange(e.target.value)}
                                  placeholder={t('dashboard.myLaunch.channelNamePlaceholder', 'Ex: Finanças Simples, TechMinuto...')}
                                  className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                                />
                                {channelName.trim() && (
                                  <p className="text-xs text-brand font-medium">✓ {channelName.trim()}</p>
                                )}
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  disabled={isGeneratingChannelNames}
                                  onClick={async () => {
                                    const niche = nicheStatus?.selected_subniche
                                      ? `${nicheStatus.selected_subniche} (${nicheStatus.selected_niche})`
                                      : (nicheStatus?.selected_niche ?? 'conteúdo geral')
                                    setIsGeneratingChannelNames(true)
                                    setChannelNameSuggestions([])
                                    try {
                                      const names = await generateChannelNames(niche)
                                      setChannelNameSuggestions(names)
                                      if (launchId) localStorage.setItem(`channelNameSuggestions_${launchId}`, JSON.stringify(names))
                                    } catch {
                                      toast.error(t('dashboard.myLaunch.channelNameError', 'Erro ao gerar sugestões. Verifique sua chave de API nas Configurações.'))
                                    } finally {
                                      setIsGeneratingChannelNames(false)
                                    }
                                  }}
                                  className="flex items-center gap-1.5"
                                >
                                  {isGeneratingChannelNames ? (
                                    <Loader2 className="size-3.5 animate-spin" />
                                  ) : (
                                    <svg viewBox="0 0 24 24" className="size-3.5 shrink-0" fill="currentColor" aria-hidden="true">
                                      <path d="M12 1.5C9.9 6.57 6.57 9.9 1.5 12c5.07 2.1 8.4 5.43 10.5 10.5C14.1 17.43 17.43 14.1 22.5 12 17.43 9.9 14.1 6.57 12 1.5z"/>
                                    </svg>
                                  )}
                                  {isGeneratingChannelNames
                                    ? t('dashboard.myLaunch.generatingNames', 'Gerando...')
                                    : t('dashboard.myLaunch.suggestWithAI', 'Sugerir nomes com IA')}
                                </Button>
                                {channelNameSuggestions.length > 0 && (
                                  <div className="rounded-lg border border-border bg-muted/30 p-3 space-y-1.5">
                                    <p className="text-xs text-muted-foreground font-medium">
                                      {t('dashboard.myLaunch.clickToSelect', 'Clique para usar:')}
                                    </p>
                                    <div className="flex flex-wrap gap-2">
                                      {channelNameSuggestions.map((name) => (
                                        <button
                                          key={name}
                                          type="button"
                                          onClick={() => handleChannelNameChange(name)}
                                          className={cn(
                                            'rounded-full border px-3 py-1 text-xs transition-colors',
                                            channelName === name
                                              ? 'border-brand bg-brand/10 text-brand font-medium'
                                              : 'border-border bg-surface text-foreground hover:border-brand hover:text-brand'
                                          )}
                                        >
                                          {name}
                                        </button>
                                      ))}
                                    </div>
                                  </div>
                                )}
                              </div>
                            )}
                            {task.task_id === 'day_4_make_channel' && channelConfigChecklist.filter((i) => i.item_id !== 'google_account').length > 0 && (
                              <div className="mt-4 rounded-lg border border-border bg-muted/20 p-4">
                                <h4 className="text-sm font-semibold text-foreground mb-2 flex items-center gap-2">
                                  <Check className="size-4 text-brand" />
                                  {t('dashboard.myLaunch.channelConfigChecklistTitle', 'Checklist de configuração do canal')}
                                </h4>
                                <p className="text-xs text-foreground-subtle mb-3">
                                  {t('dashboard.myLaunch.channelConfigChecklistHint', 'Marque cada item conforme for concluindo.')}
                                </p>
                                <ul className="space-y-2">
                                  {channelConfigChecklist.filter((item) => item.item_id !== 'google_account').map((item) => (
                                    <li key={item.item_id} className="rounded-lg border border-border bg-surface p-3">
                                      {item.sub_items.length > 0 ? (
                                        <>
                                          <div className="flex items-center gap-2">
                                            <Button
                                              type="button"
                                              variant="ghost"
                                              size="sm"
                                              className="h-8 w-8 p-0 shrink-0"
                                              onClick={() => toggleChannelConfigItemExpanded(item.item_id)}
                                              aria-expanded={expandedChannelConfigItems.has(item.item_id)}
                                            >
                                              {expandedChannelConfigItems.has(item.item_id) ? (
                                                <ChevronUp className="size-4" />
                                              ) : (
                                                <ChevronDown className="size-4" />
                                              )}
                                            </Button>
                                            <span className="font-medium text-foreground">{item.title}</span>
                                          </div>
                                          {expandedChannelConfigItems.has(item.item_id) && (
                                            <ul className="mt-3 ml-6 space-y-2 border-l-2 border-border pl-4">
                                              {item.sub_items.map((sub: ChannelConfigChecklistSubItem) => {
                                                const isSubCompleted = sub.status === 'completed'
                                                return (
                                                  <li key={sub.task_id} className="flex items-center gap-2">
                                                    <button
                                                      type="button"
                                                      onClick={() => !(updating === sub.task_id) && handleChannelConfigToggle(sub.task_id, sub.status)}
                                                      disabled={updating === sub.task_id}
                                                      className="shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                                      aria-label={isSubCompleted ? t('dashboard.myLaunch.unmark', 'Desmarcar') : t('dashboard.myLaunch.markAsDone', 'Marcar como concluído')}
                                                    >
                                                      {updating === sub.task_id ? (
                                                        <Loader2 className="size-5 animate-spin text-brand" />
                                                      ) : isSubCompleted ? (
                                                        <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                                          <Check className="size-3" />
                                                        </span>
                                                      ) : (
                                                        <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                                                      )}
                                                    </button>
                                                    <span className={cn('text-sm', isSubCompleted && 'text-foreground-subtle line-through')}>
                                                      {sub.title}
                                                    </span>
                                                  </li>
                                                )
                                              })}
                                            </ul>
                                          )}
                                        </>
                                      ) : (
                                        <div className="flex items-center gap-2">
                                          <button
                                            type="button"
                                            onClick={() =>
                                              item.task_id && !(updating === item.task_id) && handleChannelConfigToggle(item.task_id, item.status ?? 'pending')
                                            }
                                            disabled={!item.task_id || updating === item.task_id}
                                            className="shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                            aria-label={item.status === 'completed' ? t('dashboard.myLaunch.unmark', 'Desmarcar') : t('dashboard.myLaunch.markAsDone', 'Marcar como concluído')}
                                          >
                                            {item.task_id && updating === item.task_id ? (
                                              <Loader2 className="size-5 animate-spin text-brand" />
                                            ) : item.status === 'completed' ? (
                                              <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                                <Check className="size-3" />
                                              </span>
                                            ) : (
                                              <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                                            )}
                                          </button>
                                          <span className={cn('text-sm font-medium', item.status === 'completed' && 'text-foreground-subtle line-through')}>
                                            {item.title}
                                          </span>
                                        </div>
                                      )}
                                    </li>
                                  ))}
                                </ul>
                              </div>
                            )}
                            {isVideoExecution && planDay && (
                              <div className="mt-3 rounded-xl border border-border bg-surface p-4 space-y-4">
                                <div className="flex items-center gap-2 text-brand">
                                  <Video className="size-4 shrink-0" />
                                  <span className="text-sm font-medium">{t('dashboard.myLaunch.dayXOf10', 'Dia {{day}} de 10 · 3 vídeos').replace('{{day}}', String(task.day_number - 8))}</span>
                                </div>

                                {/* ── Modelagem: Seletor de Outlier de referência ── */}
                                {!isLocked && (
                                  <div className="rounded-lg border border-border bg-muted/20 p-3 space-y-2">
                                    <p className="text-xs font-semibold text-foreground flex items-center gap-1.5">
                                      🎯 {t('dashboard.myLaunch.referenceVideo', 'Vídeo de referência (Outlier)')}
                                      <span className="font-normal text-muted-foreground">— opcional</span>
                                    </p>
                                    {outlierFavorites.length === 0 ? (
                                      <p className="text-xs text-muted-foreground">
                                        {t('dashboard.myLaunch.noOutlierFavorites', 'Favorite vídeos Outliers no Explorador para usar como referência de modelagem.')}
                                      </p>
                                    ) : (
                                      <div className="flex flex-wrap gap-2">
                                        {outlierFavorites.map(fav => {
                                          const displayTitle = fav.title_translated ?? fav.title ?? fav.video_id
                                          const titleTooltip = fav.title_translated && fav.title
                                            ? `${fav.title_translated} (Original: ${fav.title})`
                                            : (fav.title ?? fav.video_id)
                                          return (
                                            <button
                                              key={fav.video_id}
                                              type="button"
                                              onClick={() => handleSelectOutlierRef(task.day_number, fav)}
                                              title={titleTooltip}
                                              className={cn(
                                                'flex items-center gap-2 rounded-lg border px-2 py-1.5 text-xs transition-colors max-w-[200px]',
                                                selectedOutlierRef[task.day_number] === fav.video_id
                                                  ? 'border-brand bg-brand/10 text-brand'
                                                  : 'border-border bg-surface text-foreground hover:border-brand hover:text-brand'
                                              )}
                                            >
                                              {fav.thumbnail_url && (
                                                <img src={fav.thumbnail_url} alt="" className="size-7 rounded shrink-0 object-cover" />
                                              )}
                                              <span className="truncate">{displayTitle}</span>
                                            </button>
                                          )
                                        })}
                                      </div>
                                    )}

                                    {/* ── Seletor de Estilo de Gancho ── */}
                                    {selectedOutlierRef[task.day_number] && (
                                      <div className="pt-1 space-y-1.5">
                                        <p className="text-xs font-semibold text-foreground flex items-center gap-1.5">
                                          🪝 {t('dashboard.myLaunch.hookStyle', 'Estilo de Gancho')}
                                        </p>
                                        <div className="flex flex-wrap gap-2">
                                          {(Object.entries(HOOK_LABELS) as [HookStyle, typeof HOOK_LABELS[HookStyle]][]).map(([key, val]) => (
                                            <button
                                              key={key}
                                              type="button"
                                              onClick={() => handleSelectHookStyle(task.day_number, key)}
                                              title={val.description}
                                              className={cn(
                                                'rounded-full border px-3 py-1 text-xs transition-colors',
                                                selectedHookStyle[task.day_number] === key
                                                  ? 'border-brand bg-brand/10 text-brand font-medium'
                                                  : 'border-border bg-surface text-foreground hover:border-brand hover:text-brand'
                                              )}
                                            >
                                              {val.emoji} {val.label}
                                            </button>
                                          ))}
                                        </div>
                                      </div>
                                    )}
                                  </div>
                                )}

                                {/* ── Tabs: Ideias + 3 Vídeos ── */}
                                <>
                                    <Tabs defaultValue="ideias" className="w-full">
                                      <TabsList className="grid w-full grid-cols-4">
                                        <TabsTrigger value="ideias" className="text-xs sm:text-sm">{t('dashboard.myLaunch.ideas', 'Ideias')}</TabsTrigger>
                                        <TabsTrigger value="video-1">{t('dashboard.myLaunch.video1', '1º vídeo')}</TabsTrigger>
                                        <TabsTrigger value="video-2">{t('dashboard.myLaunch.video2', '2º vídeo')}</TabsTrigger>
                                        <TabsTrigger value="video-3">{t('dashboard.myLaunch.video3', '3º vídeo')}</TabsTrigger>
                                      </TabsList>
                                      <TabsContent value="ideias" className="space-y-3 mt-3">
                                        {planDay.ideas && planDay.ideas.length > 0 ? (
                                          <>
                                            {planDay.ideas.map((idea, idx) => (
                                              <div key={idx} className="rounded-lg border border-border bg-surface-raised p-3">
                                                <p className="font-medium text-foreground">{sanitizeDisplayText(idea.title) || t('dashboard.myLaunch.ideaN', 'Ideia {{n}}').replace('{{n}}', String(idx + 1))}</p>
                                                {idea.description && <p className="mt-1 text-sm text-foreground-subtle whitespace-pre-wrap">{sanitizeDisplayText(idea.description)}</p>}
                                              </div>
                                            ))}
                                            {(!planDay.videos || planDay.videos.length === 0) && !isLocked && (
                                              <Button
                                                size="sm"
                                                onClick={() => handleGenerateDayScripts(task.day_number)}
                                                disabled={generatingScriptsDay !== null}
                                              >
                                                {generatingScriptsDay === task.day_number ? (
                                                  <><Loader2 className="size-4 animate-spin mr-1" />{t('dashboard.myLaunch.generatingScripts', 'Gerando roteiros…')}</>
                                                ) : selectedOutlierRef[task.day_number] ? (
                                                  <>{t('dashboard.myLaunch.generateModeledScripts', 'Gerar roteiros modelados')} 🎯</>
                                                ) : (
                                                  t('dashboard.myLaunch.generateScripts', 'Gerar roteiros')
                                                )}
                                              </Button>
                                            )}
                                            {!isLocked && data?.content_plan_id && (
                                              <Button
                                                size="sm"
                                                variant="outline"
                                                onClick={() => handleResetDay(task.day_number)}
                                                disabled={resettingDay !== null}
                                                className="ml-2"
                                              >
                                                {resettingDay === task.day_number ? (
                                                  <><Loader2 className="size-4 animate-spin mr-1" />{t('dashboard.myLaunch.clearingDay', 'Limpando…')}</>
                                                ) : (
                                                  t('dashboard.myLaunch.resetDay', 'Resetar dia')
                                                )}
                                              </Button>
                                            )}
                                          </>
                                        ) : (
                                          <>
                                            {!isLocked && data?.content_plan_id ? (
                                              <Button
                                                size="sm"
                                                onClick={() => handleGenerateDayIdeas(task.day_number)}
                                                disabled={generatingIdeasDay !== null}
                                              >
                                                {generatingIdeasDay === task.day_number ? (
                                                  <><Loader2 className="size-4 animate-spin mr-1" />{t('dashboard.myLaunch.generatingIdeas', 'Gerando ideias…')}</>
                                                ) : selectedOutlierRef[task.day_number] ? (
                                                  <>{t('dashboard.myLaunch.generateModeledIdeas', 'Gerar ideias modeladas')} 🎯</>
                                                ) : (
                                                  t('dashboard.myLaunch.generateIdeas', 'Gerar ideias')
                                                )}
                                              </Button>
                                            ) : isLocked && (
                                              <p className="text-sm text-foreground-subtle">{t('dashboard.myLaunch.completePreviousToUnlock', 'Conclua a tarefa anterior para desbloquear.')}</p>
                                            )}
                                          </>
                                        )}
                                      </TabsContent>
                                      {[1, 2, 3].map((num) => {
                                        const v = planDay.videos?.[num - 1]
                                        const scriptBlocks = v?.script
                                          ? parseScriptBlocks(Array.isArray(v.script) ? v.script.join('\n') : String(v.script))
                                          : null
                                        const isModeled = v?.modeled === true
                                        const ctrResult = ctrResults[task.day_number]
                                        const shortThumbIdx = selectedShortThumbIndex[task.day_number] ?? 0
                                        const shortThumbText = ctrResult
                                          ? toShortOverlay(ctrResult.short_thumb_options?.[shortThumbIdx] ?? ctrResult.thumbnail_text)
                                          : undefined
                                        const isCTRAnalyzing = isAnalyzingCTR[task.day_number]
                                        const videoKit = typeof window !== 'undefined' && launchId ? loadKitFromStorage(launchId, task.day_number, num) : null
                                        const hasScenes = (videoKit?.visual_scenes?.length ?? v?.visual_scenes?.length ?? 0) > 0
                                        const hasThumb = Boolean(videoKit?.generated_image_url ?? v?.generated_image_url)
                                        return (
                                          <TabsContent key={num} value={`video-${num}`} className="mt-3 space-y-3">
                                            {v ? (
                                              <>
                                                {/* Badge de modelagem */}
                                                {isModeled && v.reference_video_title && (
                                                  <p className="text-xs text-muted-foreground italic flex items-center gap-1">
                                                    <span>🎯</span>
                                                    <span>Modelado com base em: <span className="font-medium text-foreground">{v.reference_video_title}</span></span>
                                                  </p>
                                                )}

                                                {v.title && <p className="font-medium text-foreground">{sanitizeDisplayText(v.title)}</p>}

                                                {/* Script em blocos estruturados (se modelado) ou clássico */}
                                                {v.script && scriptBlocks && Object.keys(scriptBlocks).length > 1 ? (
                                                  <div className="space-y-2">
                                                    {SCRIPT_BLOCK_MARKERS.map(marker => {
                                                      const content = scriptBlocks[marker]
                                                      if (!content) return null
                                                      const cfg = SCRIPT_BLOCK_CONFIG[marker]
                                                      return (
                                                        <div key={marker} className={cn('rounded-lg border p-3', cfg.bg, cfg.border)}>
                                                          <p className={cn('text-xs font-semibold mb-1', cfg.color)}>
                                                            {cfg.emoji} {cfg.label}
                                                          </p>
                                                          <p className="text-sm text-foreground whitespace-pre-wrap">{sanitizeDisplayText(content)}</p>
                                                        </div>
                                                      )
                                                    })}
                                                    {/* Botão Remodelar */}
                                                    {!isLocked && selectedOutlierRef[task.day_number] && (
                                                      <Button
                                                        type="button"
                                                        variant="outline"
                                                        size="sm"
                                                        disabled={generatingScriptsDay !== null}
                                                        onClick={() => {
                                                          const styles = Object.keys(HOOK_LABELS) as HookStyle[]
                                                          const current = selectedHookStyle[task.day_number]
                                                          const idx = current ? styles.indexOf(current) : -1
                                                          const next = styles[(idx + 1) % styles.length]
                                                          handleSelectHookStyle(task.day_number, next)
                                                          handleGenerateDayScripts(task.day_number, next)
                                                        }}
                                                      >
                                                        {generatingScriptsDay === task.day_number ? (
                                                          <><Loader2 className="size-3.5 animate-spin mr-1" />{t('dashboard.myLaunch.remodeling', 'Remodelando…')}</>
                                                        ) : (
                                                          t('dashboard.myLaunch.remodelWithNextHook', '🔄 Remodelar com outro Gancho')
                                                        )}
                                                      </Button>
                                                    )}
                                                  </div>
                                                ) : (
                                                  <>
                                                    {v.hook && (
                                                      <p className="text-sm text-foreground whitespace-pre-wrap">
                                                        <span className="text-foreground-subtle">Hook:</span> {sanitizeDisplayText(v.hook)}
                                                      </p>
                                                    )}
                                                    {v.script && (
                                                      <div className="text-sm text-foreground whitespace-pre-wrap rounded-lg border border-border bg-surface-raised p-3 max-h-[320px] overflow-y-auto">
                                                        <span className="text-foreground-subtle">Roteiro:</span>
                                                        <div className="mt-1">{sanitizeDisplayText(Array.isArray(v.script) ? v.script.join('\n') : String(v.script))}</div>
                                                      </div>
                                                    )}
                                                  </>
                                                )}

                                                {/* ── CTR Advisor ── */}
                                                {!isLocked && (
                                                  <div className="rounded-lg border border-border bg-surface p-3 space-y-2">
                                                    <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">🎨 {t('dashboard.myLaunch.ctrAdvisor', 'Estratégia de Clique (CTR Advisor)')}</p>
                                                    <div className="flex gap-2">
                                                      <input
                                                        type="text"
                                                        value={ctrTitleDraft[task.day_number] ?? (v.title ?? '')}
                                                        onChange={e => setCtrTitleDraft(prev => ({ ...prev, [task.day_number]: e.target.value }))}
                                                        placeholder={t('dashboard.myLaunch.ctrTitlePlaceholder', 'Cole ou edite o título do vídeo...')}
                                                        className="flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                                                      />
                                                      <Button
                                                        type="button"
                                                        size="sm"
                                                        variant="outline"
                                                        onClick={() => handleAnalyzeCTR(task.day_number, (ctrTitleDraft[task.day_number] ?? v.title ?? '').trim())}
                                                        disabled={isCTRAnalyzing || !((ctrTitleDraft[task.day_number] ?? v.title ?? '').trim())}
                                                      >
                                                        {isCTRAnalyzing ? <Loader2 className="size-3.5 animate-spin" /> : t('dashboard.myLaunch.analyze', 'Analisar')}
                                                      </Button>
                                                    </div>

                                                    {ctrResult && (
                                                      <div className="space-y-2 pt-1">
                                                        {/* Score gauge */}
                                                        <div className="flex items-center gap-3">
                                                          <div className="text-2xl font-bold text-brand leading-none">{ctrResult.score}</div>
                                                          <div className="flex-1 space-y-1">
                                                            <div className="h-1.5 rounded-full bg-muted overflow-hidden">
                                                              <div style={{ width: `${ctrResult.score}%` }} className="h-full bg-brand transition-all" />
                                                            </div>
                                                            <div className="flex justify-between text-xs font-medium text-muted-foreground uppercase tracking-wide">
                                                              <span>Clareza {ctrResult.clarity}/10</span>
                                                              <span>Curiosidade {ctrResult.curiosity}/10</span>
                                                              <span>Emoção {ctrResult.emotion}/10</span>
                                                            </div>
                                                          </div>
                                                        </div>
                                                        {/* Título do vídeo (sugerido) — acima do overlay */}
                                                        <button
                                                          type="button"
                                                          onClick={() => handleUseCtrSuggestion(task.day_number, ctrResult.improved_title)}
                                                          className="w-full text-left rounded-lg border border-border bg-muted/20 px-3 py-2 text-sm hover:bg-muted/40 transition-colors"
                                                        >
                                                          <span className="text-xs font-medium text-muted-foreground uppercase tracking-wide block mb-0.5">{t('dashboard.myLaunch.videoTitleSuggested', 'Título do vídeo (sugerido)')}</span>
                                                          <span className="font-medium text-foreground">{ctrResult.improved_title}</span>
                                                          <span className="text-xs text-muted-foreground ml-2">(clique para usar)</span>
                                                        </button>
                                                        {/* Texto para overlay da thumb: mais compacto */}
                                                        <div className="space-y-1.5 rounded-lg border border-border bg-muted/30 p-2">
                                                          <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                                                            {t('dashboard.myLaunch.textOverlayThumb', 'Texto para overlay da thumb (3-4 palavras)')}
                                                          </p>
                                                          <p className="text-center text-sm font-bold uppercase tracking-wide text-foreground">
                                                            {shortThumbText ?? toShortOverlay(ctrResult.thumbnail_text)}
                                                          </p>
                                                          <div className="flex flex-wrap gap-1.5">
                                                            {(ctrResult.short_thumb_options?.length ? ctrResult.short_thumb_options : [ctrResult.thumbnail_text]).map((opt, idx) => {
                                                              const sel = selectedShortThumbIndex[task.day_number] ?? 0
                                                              const shortOpt = toShortOverlay(opt)
                                                              return (
                                                                <button
                                                                  key={idx}
                                                                  type="button"
                                                                  onClick={() => setSelectedShortThumbIndex(prev => ({ ...prev, [task.day_number]: idx }))}
                                                                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium transition-colors ${sel === idx ? 'bg-brand text-primary-foreground' : 'bg-muted text-muted-foreground hover:bg-muted/80'}`}
                                                                >
                                                                  {shortOpt}
                                                                </button>
                                                              )
                                                            })}
                                                          </div>
                                                        </div>
                                                        {/* Conceito da Thumbnail: atualiza após Gerar thumbnail (conceito usado na geração); senão mostra do CTR */}
                                                        {(() => {
                                                          const thumbKey = `${task.day_number}-${num}`
                                                          const conceptDisplay = (lastThumbConceptByVideo[thumbKey] ?? ctrResult?.thumbnail_concept ?? videoKit?.thumbnail_concept ?? v?.thumbnail_concept) || ''
                                                          return (
                                                            <div className="rounded-lg border border-border bg-muted/20 p-2 text-xs space-y-1.5">
                                                              <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">Conceito da Thumbnail</p>
                                                              <p className="text-foreground">{conceptDisplay || '—'}</p>
                                                              <Button
                                                                type="button"
                                                                variant="outline"
                                                                size="sm"
                                                                className="gap-1 h-7 text-[11px] px-2 mt-1"
                                                                onClick={async () => {
                                                                  const central = (conceptDisplay || '').trim() || 'Central visual based on the video topic.'
                                                                  const shortText = ((shortThumbText ?? toShortOverlay(ctrResult.thumbnail_text)) || 'WATCH NOW').trim().toUpperCase()
                                                                  const toCopy = `Cinematic YouTube thumbnail, high contrast, vibrant colors. Central Visual: ${central}. Typography Integration: Write the text "${shortText}" in a massive, bold yellow font in the upper left corner. Ensure the text is clear, legible, and integrated into the scene. NO other random letters or labels elsewhere.`
                                                                  await navigator.clipboard.writeText(toCopy)
                                                                  toast.success(t('common.copied', 'Copiado!'))
                                                                }}
                                                              >
                                                                <Copy className="h-3 w-3" />
                                                                {t('kitViral.copyTextForThumb', 'Copiar texto para thumb')}
                                                              </Button>
                                                            </div>
                                                          )
                                                        })()}
                                                        <p className="text-xs text-muted-foreground">{ctrResult.feedback}</p>
                                                      </div>
                                                    )}
                                                  </div>
                                                )}

                                                {/* ── Ações: Cenas, Thumb, ElevenLabs ── */}
                                                <div className="rounded-lg border border-border bg-muted/20 p-3 space-y-2">
                                                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                                                    {t('dashboard.myLaunch.videoActionsTitle', 'Kit do vídeo')}
                                                  </p>
                                                  <div className="flex flex-wrap gap-2">
                                                    <Button
                                                      type="button"
                                                      variant="outline"
                                                      size="sm"
                                                      className="gap-1.5"
                                                      onClick={async () => {
                                                        const scriptText = Array.isArray(v.script) ? v.script.join('\n') : String(v.script ?? '')
                                                        if (scriptText.length < 50) {
                                                          toast.error(t('dashboard.myLaunch.scriptTooShortForScenes', 'Roteiro muito curto para gerar cenas.'))
                                                          return
                                                        }
                                                        const key = `${task.day_number}-${num}`
                                                        setGeneratingScenesKey(key)
                                                        try {
                                                          const res = await generateVisualScript(scriptText)
                                                          const niche = nicheStatus?.selected_subniche
                                                            ? `${nicheStatus.selected_subniche} (${nicheStatus.selected_niche})`
                                                            : (nicheStatus?.selected_niche ?? '')
                                                          saveKitToStorage(
                                                            {
                                                              script: scriptText,
                                                              formatted_script: scriptText,
                                                              narration_ready_text: scriptText,
                                                              topic: (ctrTitleDraft[task.day_number] ?? v.title ?? '').trim() || (v.title ?? ''),
                                                              niche: nicheStatus?.selected_niche ?? '',
                                                              subniche: nicheStatus?.selected_subniche ?? '',
                                                              visual_scenes: res.scenes,
                                                              ...(ctrResult && {
                                                                thumbnail_text: shortThumbText ?? toShortOverlay(ctrResult.thumbnail_text),
                                                                short_thumb_options: (ctrResult.short_thumb_options ?? [ctrResult.thumbnail_text]).slice(0, 3).map(o => toShortOverlay(o)),
                                                                selected_thumb_option_index: shortThumbIdx,
                                                                thumbnail_concept: ctrResult.thumbnail_concept,
                                                                ctr_score: ctrResult.score,
                                                                ctr_suggestion: ctrResult.feedback,
                                                              }),
                                                            },
                                                            launchId ? { launchId, dayNumber: task.day_number, videoIndex: num } : undefined
                                                          )
                                                          if (data?.content_plan_id && planDay?.videos) {
                                                            const updatedVideos = [...planDay.videos]
                                                            const current = updatedVideos[num - 1] ?? {}
                                                            updatedVideos[num - 1] = { ...current, visual_scenes: res.scenes }
                                                            await updatePlanDay(data.content_plan_id, task.day_number, { videos: updatedVideos })
                                                            await refreshPlanDays()
                                                          }
                                                          toast.success(t('dashboard.myLaunch.scenesGenerated', 'Guia de cenas gerado!'), { description: t('dashboard.myLaunch.scenesGeneratedPersist', 'Dados salvos. Abra o Kit Viral quando quiser.') })
                                                        } catch {
                                                          toast.error(t('dashboard.myLaunch.scenesError', 'Erro ao gerar guia de cenas.'))
                                                        } finally {
                                                          setGeneratingScenesKey(null)
                                                        }
                                                      }}
                                                      disabled={generatingScenesKey !== null}
                                                    >
                                                      {generatingScenesKey === `${task.day_number}-${num}` ? (
                                                        <Loader2 className="size-3.5 animate-spin" />
                                                      ) : (
                                                        <Film className="size-3.5" />
                                                      )}
                                                      {hasScenes ? t('dashboard.myLaunch.regenerateSceneGuide', 'Regerar guia de cenas') : t('dashboard.myLaunch.generateSceneGuide', 'Gerar guia de cenas')}
                                                    </Button>
                                                    {/* Etapa 1: gera só o conceito/prompt (texto); não gera imagem */}
                                                    <Button
                                                      type="button"
                                                      variant="outline"
                                                      size="sm"
                                                      className="gap-1.5"
                                                      onClick={async () => {
                                                        const title = (v.title ?? '').trim()
                                                        if (!title) {
                                                          toast.error(t('dashboard.myLaunch.needTitleForThumb', 'Título necessário para gerar thumbnail.'))
                                                          return
                                                        }
                                                        const thumbKey = `${task.day_number}-${num}`
                                                        setGeneratingThumbPromptKey(thumbKey)
                                                        try {
                                                          const scriptText = Array.isArray(v.script) ? v.script.join('\n') : String(v.script ?? '')
                                                          const res = await generateThumbnail({
                                                            title,
                                                            niche: nicheStatus?.selected_niche,
                                                            script: scriptText.length >= 50 ? scriptText : undefined,
                                                            thumbnail_text_hint: shortThumbText ?? ctrResult?.thumbnail_text,
                                                            model_tier: 'standard',
                                                            project_id: data?.content_plan_id ? `launch_${launchId}_day_${task.day_number}_v${num}` : undefined,
                                                            concept_only: true,
                                                          })
                                                          if (res.thumbnail_concept_used?.trim()) {
                                                            setLastThumbConceptByVideo(prev => ({ ...prev, [thumbKey]: res.thumbnail_concept_used!.trim() }))
                                                            if (data?.content_plan_id && planDay?.videos) {
                                                              const updatedVideos = [...planDay.videos]
                                                              const current = updatedVideos[num - 1] ?? {}
                                                              updatedVideos[num - 1] = { ...current, thumbnail_concept: res.thumbnail_concept_used.trim() }
                                                              await updatePlanDay(data.content_plan_id, task.day_number, { videos: updatedVideos })
                                                              await refreshPlanDays()
                                                            }
                                                          }
                                                          toast.success(t('dashboard.myLaunch.thumbPromptGenerated', 'Prompt da thumbnail gerado. Agora clique em "Gerar a Thumbnail".'))
                                                        } catch (e) {
                                                          toast.error(e instanceof Error ? e.message : t('dashboard.myLaunch.thumbError', 'Erro ao gerar prompt da thumbnail.'))
                                                        } finally {
                                                          setGeneratingThumbPromptKey(null)
                                                        }
                                                      }}
                                                      disabled={generatingThumbPromptKey !== null}
                                                    >
                                                      {generatingThumbPromptKey === `${task.day_number}-${num}` ? (
                                                        <Loader2 className="size-3.5 animate-spin" />
                                                      ) : (
                                                        <FileText className="size-3.5" />
                                                      )}
                                                      {t('dashboard.myLaunch.generateThumbPrompt', 'Gerar Prompt Thumbnail')}
                                                    </Button>
                                                    {/* Copiar prompt Thumbnail: aparece no Kit do vídeo quando já existe conceito (após Gerar Prompt ou do CTR) */}
                                                    {(lastThumbConceptByVideo[`${task.day_number}-${num}`] ?? ctrResult?.thumbnail_concept ?? videoKit?.thumbnail_concept ?? v?.thumbnail_concept) && (
                                                      <Button
                                                        type="button"
                                                        variant="outline"
                                                        size="sm"
                                                        className="gap-1.5"
                                                        onClick={async () => {
                                                          const thumbKey = `${task.day_number}-${num}`
                                                          const conceptDisplay = (lastThumbConceptByVideo[thumbKey] ?? ctrResult?.thumbnail_concept ?? videoKit?.thumbnail_concept ?? v?.thumbnail_concept ?? '').trim() || 'Central visual based on the video topic.'
                                                          const shortText = ((shortThumbText ?? toShortOverlay(ctrResult?.thumbnail_text)) || 'WATCH NOW').trim().toUpperCase()
                                                          const toCopy = `Cinematic YouTube thumbnail, high contrast, vibrant colors. Central Visual: ${conceptDisplay}. Typography Integration: Write the text "${shortText}" in a massive, bold yellow font in the upper left corner. Ensure the text is clear, legible, and integrated into the scene. NO other random letters or labels elsewhere.`
                                                          await navigator.clipboard.writeText(toCopy)
                                                          toast.success(t('common.copied', 'Copiado!'))
                                                        }}
                                                      >
                                                        <Copy className="size-3.5" />
                                                        {t('dashboard.myLaunch.copyThumbPrompt', 'Copiar prompt Thumbnail')}
                                                      </Button>
                                                    )}
                                                    {/* Etapa 2: gera a imagem (só aparece quando há conceito: gerado aqui ou vindo do kit/plano) */}
                                                    {(lastThumbConceptByVideo[`${task.day_number}-${num}`] || videoKit?.thumbnail_concept || v?.thumbnail_concept) && (
                                                      <Button
                                                        type="button"
                                                        variant="outline"
                                                        size="sm"
                                                        className="gap-1.5"
                                                        onClick={async () => {
                                                          const title = (v.title ?? '').trim()
                                                          if (!title) return
                                                          const thumbKey = `${task.day_number}-${num}`
                                                          const concept = (lastThumbConceptByVideo[thumbKey] || videoKit?.thumbnail_concept || v?.thumbnail_concept || '').trim()
                                                          if (!concept) return
                                                          setGeneratingThumbKey(thumbKey)
                                                          try {
                                                            const scriptText = Array.isArray(v.script) ? v.script.join('\n') : String(v.script ?? '')
                                                            const res = await generateThumbnail({
                                                              title,
                                                              niche: nicheStatus?.selected_niche,
                                                              script: scriptText.length >= 50 ? scriptText : undefined,
                                                              thumbnail_text_hint: shortThumbText ?? ctrResult?.thumbnail_text,
                                                              model_tier: 'standard',
                                                              project_id: data?.content_plan_id ? `launch_${launchId}_day_${task.day_number}_v${num}` : undefined,
                                                              concept_only: false,
                                                              thumbnail_concept_used: concept,
                                                            })
                                                            const niche = nicheStatus?.selected_subniche
                                                              ? `${nicheStatus.selected_subniche} (${nicheStatus.selected_niche})`
                                                              : (nicheStatus?.selected_niche ?? '')
                                                            saveKitToStorage(
                                                              {
                                                                script: scriptText,
                                                                formatted_script: scriptText,
                                                                narration_ready_text: scriptText,
                                                                topic: (ctrTitleDraft[task.day_number] ?? v.title ?? '').trim() || (v.title ?? ''),
                                                                niche: nicheStatus?.selected_niche ?? '',
                                                                subniche: nicheStatus?.selected_subniche ?? '',
                                                                thumbnail_concept: (res.thumbnail_concept_used?.trim()) ?? concept,
                                                                thumbnail_text: shortThumbText ?? toShortOverlay(ctrResult?.thumbnail_text),
                                                                short_thumb_options: (ctrResult?.short_thumb_options ?? [ctrResult?.thumbnail_text].filter(Boolean)).slice(0, 3).map(o => toShortOverlay(o)),
                                                                selected_thumb_option_index: shortThumbIdx,
                                                                ctr_score: ctrResult?.score,
                                                                ctr_suggestion: ctrResult?.feedback,
                                                                generated_image_url: res.image_url ?? undefined,
                                                                generated_thumbnail_text: toShortOverlay(res.thumbnail_text) !== 'WATCH NOW' ? toShortOverlay(res.thumbnail_text) : undefined,
                                                                generated_prompt_used: res.prompt_used ?? undefined,
                                                                thumbnail_model_used: res.model_used,
                                                                thumbnail_tier_at_generation: res.tier_at_generation as 'standard' | 'pro',
                                                              },
                                                              launchId ? { launchId, dayNumber: task.day_number, videoIndex: num } : undefined
                                                            )
                                                            if (data?.content_plan_id && planDay?.videos) {
                                                              const updatedVideos = [...planDay.videos]
                                                              const current = updatedVideos[num - 1] ?? {}
                                                              updatedVideos[num - 1] = {
                                                                ...current,
                                                                thumbnail_concept: (res.thumbnail_concept_used?.trim()) ?? concept,
                                                                generated_image_url: res.image_url ?? undefined,
                                                                generated_thumbnail_text: toShortOverlay(res.thumbnail_text) !== 'WATCH NOW' ? toShortOverlay(res.thumbnail_text) : undefined,
                                                                generated_prompt_used: res.prompt_used ?? undefined,
                                                                thumbnail_model_used: res.model_used,
                                                                thumbnail_tier_at_generation: res.tier_at_generation as string | undefined,
                                                              }
                                                              await updatePlanDay(data.content_plan_id, task.day_number, { videos: updatedVideos })
                                                              await refreshPlanDays()
                                                            }
                                                            toast.success(t('dashboard.myLaunch.thumbGenerated', 'Thumbnail gerada!'), { description: t('dashboard.myLaunch.thumbGeneratedPersist', 'Dados salvos. Abra o Kit Viral quando quiser.') })
                                                          } catch (e) {
                                                            toast.error(e instanceof Error ? e.message : t('dashboard.myLaunch.thumbError', 'Erro ao gerar thumbnail.'))
                                                          } finally {
                                                            setGeneratingThumbKey(null)
                                                          }
                                                        }}
                                                        disabled={generatingThumbKey !== null}
                                                      >
                                                        {generatingThumbKey === `${task.day_number}-${num}` ? (
                                                          <Loader2 className="size-3.5 animate-spin" />
                                                        ) : (
                                                          <ImageIcon className="size-3.5" />
                                                        )}
                                                        {hasThumb ? t('dashboard.myLaunch.regenerateThumbnail', 'Regerar thumbnail') : t('dashboard.myLaunch.generateThumbImage', 'Gerar a Thumbnail')}
                                                      </Button>
                                                    )}
                                                    <Button
                                                      type="button"
                                                      variant="outline"
                                                      size="sm"
                                                      className="gap-1.5"
                                                      onClick={async () => {
                                                        const scriptText = Array.isArray(v.script) ? v.script.join('\n') : String(v.script ?? '')
                                                        try {
                                                          await navigator.clipboard.writeText(scriptText)
                                                          toast.success(t('dashboard.myLaunch.copiedForElevenLabs', 'Texto copiado! Cole no ElevenLabs ou Play.ht.'))
                                                        } catch {
                                                          toast.error(t('dashboard.myLaunch.copyError', 'Erro ao copiar.'))
                                                        }
                                                      }}
                                                    >
                                                      <Copy className="size-3.5" />
                                                      {t('dashboard.myLaunch.copyForElevenLabs', 'Copiar para ElevenLabs')}
                                                    </Button>
                                                    <Button
                                                      type="button"
                                                      variant="default"
                                                      size="sm"
                                                      className="gap-1.5"
                                                        onClick={() => {
                                                        const scriptText = Array.isArray(v.script) ? v.script.join('\n') : String(v.script ?? '')
                                                        saveKitToStorage(
                                                          {
                                                            script: scriptText,
                                                            formatted_script: scriptText,
                                                            narration_ready_text: scriptText,
                                                            topic: (ctrTitleDraft[task.day_number] ?? v.title ?? '').trim() || (v.title ?? ''),
                                                            niche: nicheStatus?.selected_niche ?? '',
                                                            subniche: nicheStatus?.selected_subniche ?? '',
                                                            thumbnail_concept: ctrResult?.thumbnail_concept ?? v?.thumbnail_concept,
                                                            thumbnail_text: shortThumbText ?? toShortOverlay(ctrResult?.thumbnail_text),
                                                            short_thumb_options: (ctrResult?.short_thumb_options ?? [ctrResult?.thumbnail_text].filter(Boolean)).slice(0, 3).map(o => toShortOverlay(o)),
                                                            selected_thumb_option_index: shortThumbIdx,
                                                            ctr_score: ctrResult?.score,
                                                            ctr_suggestion: ctrResult?.feedback,
                                                            visual_scenes: v?.visual_scenes ?? videoKit?.visual_scenes,
                                                            generated_image_url: v?.generated_image_url ?? videoKit?.generated_image_url,
                                                            generated_thumbnail_text: v?.generated_thumbnail_text ?? videoKit?.generated_thumbnail_text,
                                                            generated_prompt_used: v?.generated_prompt_used ?? videoKit?.generated_prompt_used,
                                                          },
                                                          launchId ? { launchId, dayNumber: task.day_number, videoIndex: num } : undefined
                                                        )
                                                        router.push(launchId ? `/dashboard/kit-viral?launch_id=${launchId}&day=${task.day_number}&video=${num}` : '/dashboard/kit-viral')
                                                      }}
                                                    >
                                                      <ExternalLink className="size-3.5" />
                                                      {t('dashboard.myLaunch.openKitViral', 'Abrir no Kit Viral')}
                                                    </Button>
                                                  </div>
                                                </div>
                                              </>
                                            ) : (
                                              <p className="text-sm text-foreground-subtle">
                                                {planDay.ideas && planDay.ideas.length > 0
                                                  ? t('dashboard.myLaunch.generateScriptsFirst', 'Gere os roteiros na aba Ideias.')
                                                  : t('dashboard.myLaunch.generateIdeasFirst', 'Gere as ideias primeiro.')}
                                              </p>
                                            )}
                                          </TabsContent>
                                        )
                                      })}
                                    </Tabs>
                                </>
                              </div>
                            )}
                            {isVideoExecution && !planDay && data?.content_plan_id && (
                              <p className="mt-2 text-sm text-foreground-subtle">
                                {planDaysLoadFailed ? t('dashboard.myLaunch.planNoScripts', 'Plano sem roteiros. Crie o plano novamente.') : t('dashboard.myLaunch.loadingScripts', 'Carregando roteiros…')}
                              </p>
                            )}
                            {isVideoExecution && !data?.content_plan_id && (
                              <p className="mt-2 text-sm text-foreground-subtle">
                                {t('dashboard.myLaunch.createPlanToUnlock', 'Crie seu plano no card acima para desbloquear a geração de ideias e roteiros por dia.')}
                              </p>
                            )}
                            {isDay6Channels && (
                              <div className="mt-3 rounded-lg border border-border bg-surface p-3 text-sm space-y-3">
                                {trackedChannels.length > 0 ? (
                                  <>
                                    <p className="font-medium text-foreground flex items-center gap-2">
                                      <Users className="size-4 text-brand" />
                                      {trackedChannels.length} canal(is) no Rastreador
                                    </p>
                                    <div className="flex flex-wrap gap-3">
                                      {trackedChannels.slice(0, 10).map((ch) => (
                                        <div
                                          key={ch.id}
                                          className="flex items-center gap-2 rounded-lg border border-border bg-surface-raised p-2 min-w-0 max-w-[220px]"
                                        >
                                          <div className="size-10 shrink-0 overflow-hidden rounded-full bg-muted">
                                            {ch.thumbnail_url ? (
                                              <img
                                                src={ch.thumbnail_url}
                                                alt=""
                                                className="size-10 object-cover"
                                              />
                                            ) : (
                                              <div className="flex size-10 items-center justify-center text-muted-foreground">
                                                <Users className="size-5" />
                                              </div>
                                            )}
                                          </div>
                                          <div className="min-w-0 flex-1">
                                            <p className="truncate font-medium text-foreground">
                                              {ch.title || ch.custom_url || ch.id}
                                            </p>
                                            {(ch.sub_count != null || ch.video_count != null) && (
                                              <p className="text-xs text-foreground-subtle">
                                                {ch.sub_count != null
                                                  ? `${(ch.sub_count / 1000).toFixed(1)}K inscritos`
                                                  : ''}
                                                {ch.sub_count != null && ch.video_count != null ? ' · ' : ''}
                                                {ch.video_count != null ? `${ch.video_count} vídeos` : ''}
                                              </p>
                                            )}
                                          </div>
                                        </div>
                                      ))}
                                    </div>
                                    {trackedChannels.length > 10 && (
                                      <p className="text-xs text-foreground-subtle">{t('dashboard.myLaunch.moreChannels', '+ {{count}} mais').replace('{{count}}', String(trackedChannels.length - 10))}</p>
                                    )}
                                    <Link href={task.action_route ?? '/dashboard/channel-discovery'}>
                                      <Button type="button" size="sm" variant="outline">
                                        {task.action_label ?? t('dashboard.myLaunch.goToDiscovery', 'Ir para Descoberta')}
                                      </Button>
                                    </Link>
                                  </>
                                ) : (
                                  <>
                                    <p className="text-foreground-subtle">
                                      {t('dashboard.myLaunch.noChannelsInTracker', 'Nenhum canal no Rastreador ainda. Use a Descoberta de Canais para adicionar canais do seu nicho; depois você poderá criar seu plano e gerar ideias por dia.')}
                                    </p>
                                    <Link href={task.action_route ?? '/dashboard/channel-discovery'}>
                                      <Button type="button" size="sm">
                                        {t('dashboard.myLaunch.goToChannelDiscovery', 'Ir para Descoberta de Canais')}
                                      </Button>
                                    </Link>
                                  </>
                                )}
                              </div>
                            )}
                            {isDay2Niche && (
                              <div className="mt-3 rounded-lg border border-border bg-surface p-3 text-sm space-y-3">
                                {(nicheStatus?.selected_niche || nicheStatus?.selected_subniche) && (
                                  <div className="flex flex-wrap items-center gap-2">
                                    <p className="text-foreground">
                                      <span className="font-medium">{t('dashboard.myLaunch.yourNiche', 'Seu nicho:')}</span>{' '}
                                      {nicheStatus.selected_subniche
                                        ? `${translateNicheName(nicheStatus.selected_niche ?? '')} → ${translateNicheName(nicheStatus.selected_subniche)}`
                                        : translateNicheName(nicheStatus.selected_niche ?? '')}
                                    </p>
                                    <Link href={launchId ? `/dashboard/starter-wizard?launch_id=${launchId}` : '/dashboard/starter-wizard'}>
                                      <Button type="button" variant="outline" size="sm">
                                        {t('dashboard.myLaunch.changeNiche', 'Alterar nicho')}
                                      </Button>
                                    </Link>
                                  </div>
                                )}
                                {nicheIntelligence ? (
                                  <>
                                    {nicheIntelligence.rpm_benchmark != null && nicheIntelligence.rpm_benchmark > 0 && (
                                      <div className="text-foreground-subtle">
                                        <span className="font-medium text-foreground">{t('starterExt.typicalRpm', 'RPM típico neste nicho:')}</span>{' '}
                                        <Badge variant="secondary">${nicheIntelligence.rpm_benchmark.toFixed(2)} / 1k views</Badge>
                                      </div>
                                    )}
                                    {nicheIntelligence.example_channels.length > 0 && (
                                      <>
                                        <p className="font-medium text-foreground">{t('myLaunchExt.referenceChannels', 'Canais de referência')}</p>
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
                                                {typeof c === 'object' && c.name ? c.name : t('starterExt.channelLabel', 'Canal {{n}}').replace('{{n}}', String(i + 1))}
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
                                      {t('myLaunchExt.rpmChannelsHint', 'Para ver RPM e canais de referência do seu nicho, escolha um no Starter AI.')}
                                    </p>
                                    <Link href={launchId ? `/dashboard/starter-wizard?launch_id=${launchId}` : '/dashboard/starter-wizard'}>
                                      <Button type="button" size="sm">
                                        {t('myLaunchExt.chooseNicheStarter', 'Escolher Nicho')}
                                      </Button>
                                    </Link>
                                  </>
                                )}
                              </div>
                            )}
                            {!isLocked &&
                              !isVideoExecution &&
                              (task.action_label || task.action_type === 'confirm') &&
                              task.task_id !== 'day_1_niche' &&
                              task.task_id !== 'day_2_niche' &&
                              task.task_id !== 'day_6_optimize' && (
                              <div className="mt-3">
                                {task.action_route ? (
                                  <Link href={task.action_route === '/dashboard/videos' && data?.launch_id ? `${task.action_route}?launch_id=${data.launch_id}` : task.action_route}>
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
                            {!isLocked && isDay2Niche && (nicheIntelligence || nicheStatus) && (
                              <div className="mt-3">
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => handleTaskToggle(task)}
                                  disabled={updating === task.task_id}
                                >
                                  {task.status === 'completed' ? t('dashboard.myLaunch.undo', 'Desfazer') : t('dashboard.myLaunch.confirmNiche', 'Confirmar meu nicho')}
                                </Button>
                              </div>
                            )}
                            </>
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
          <p className="text-foreground-subtle">{t('myLaunchExt.roadmapLoadFailed', 'Não foi possível carregar o roadmap.')}</p>
        )}
      </div>

      <Dialog
        open={editModalOpen}
        onOpenChange={setEditModalOpen}
        title={t('myLaunchExt.editLaunch', 'Editar lançamento')}
        description={t('myLaunchExt.editLaunchDesc', 'Altere o nome ou outros dados do lançamento.')}
        loading={isUpdatingLaunch}
        preventCloseOnLoading
      >
        <div className="space-y-4">
          <div>
            <label htmlFor="edit-launch-name-my" className="block text-sm font-medium text-foreground mb-1">
              {t('myLaunchExt.launchName', 'Nome do lançamento')}
            </label>
            <Input
              id="edit-launch-name-my"
              type="text"
              placeholder={t('myLaunchExt.launchNamePlaceholder', 'Ex: Canal de Tecnologia')}
              value={editLaunchName}
              onChange={(e) => setEditLaunchName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleConfirmEditLaunch()}
              disabled={isUpdatingLaunch}
              maxLength={200}
              className="w-full"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-foreground mb-1" title={t('myLaunchExt.tooltipKeyword', 'Ative para pesquisar tendências diretamente no mercado americano e encontrar nichos de alto CPM.')}>
              {t('myLaunchExt.targetMarket', 'Mercado alvo')}
            </label>
            <select
              value={editTargetMarket}
              onChange={(e) => setEditTargetMarket(e.target.value as 'BR' | 'GLOBAL')}
              disabled={isUpdatingLaunch}
              className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <option value="BR">{t('myLaunchExt.marketNational', 'BR — volume Brasil, roteiros em PT-BR')}</option>
              <option value="GLOBAL">{t('myLaunchExt.marketGlobal', 'Global — CPM alto (USA/UK), roteiros em EN-US')}</option>
            </select>
            <p className="mt-1 text-xs text-muted-foreground" title={t('myLaunchExt.tooltipScript', "Selecione 'Inglês (US)' para que a IA gere um roteiro com gírias e ganchos nativos dos EUA.")}>
              {editTargetMarket === 'GLOBAL'
                ? t('myLaunchExt.scriptLanguageEn', 'Idioma dos roteiros: Inglês (EN-US)')
                : t('myLaunchExt.scriptLanguagePt', 'Idioma dos roteiros: Português (PT-BR)')}
            </p>
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setEditModalOpen(false)}
              disabled={isUpdatingLaunch}
            >
              {t('common.cancel', 'Cancelar')}
            </Button>
            <Button
              type="button"
              onClick={handleConfirmEditLaunch}
              disabled={isUpdatingLaunch || !editLaunchName.trim()}
              className="gap-2"
            >
              {isUpdatingLaunch ? <Loader2 className="size-4 animate-spin" /> : null}
              {t('common.save', 'Salvar')}
            </Button>
          </div>
        </div>
      </Dialog>

      <Dialog
        open={createModalOpen}
        onOpenChange={setCreateModalOpen}
        title={t('myLaunchExt.createNewLaunch', 'Criar novo lançamento')}
        description={t('myLaunchExt.createNewLaunchDesc', 'Dê um nome ao seu lançamento para identificá-lo depois.')}
        loading={isResettingLaunch}
        preventCloseOnLoading
      >
        <div className="space-y-4">
          <div>
            <label htmlFor="launch-name-my" className="block text-sm font-medium text-foreground mb-1">
              {t('myLaunchExt.launchName', 'Nome do lançamento')}
            </label>
            <Input
              id="launch-name-my"
              type="text"
              placeholder={t('myLaunchExt.launchNamePlaceholder', 'Ex: Canal de Tecnologia')}
              value={newLaunchName}
              onChange={(e) => setNewLaunchName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleConfirmCreateNewLaunch()}
              disabled={isResettingLaunch}
              maxLength={200}
              className="w-full"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-foreground mb-1" title={t('myLaunchExt.tooltipKeyword', 'Ative para pesquisar tendências diretamente no mercado americano e encontrar nichos de alto CPM.')}>
              {t('myLaunchExt.targetMarket', 'Mercado alvo')}
            </label>
            <select
              value={newLaunchTargetMarket}
              onChange={(e) => setNewLaunchTargetMarket(e.target.value as 'BR' | 'GLOBAL')}
              disabled={isResettingLaunch}
              className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <option value="BR">{t('myLaunchExt.marketNational', 'BR — volume Brasil, roteiros em PT-BR')}</option>
              <option value="GLOBAL">{t('myLaunchExt.marketGlobal', 'Global — CPM alto (USA/UK), roteiros em EN-US')}</option>
            </select>
            <p className="mt-1 text-xs text-muted-foreground" title={t('myLaunchExt.tooltipScript', "Selecione 'Inglês (US)' para que a IA gere um roteiro com gírias e ganchos nativos dos EUA.")}>
              {newLaunchTargetMarket === 'GLOBAL'
                ? t('myLaunchExt.scriptLanguageEn', 'Idioma dos roteiros: Inglês (EN-US)')
                : t('myLaunchExt.scriptLanguagePt', 'Idioma dos roteiros: Português (PT-BR)')}
            </p>
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCreateModalOpen(false)}
              disabled={isResettingLaunch}
            >
              {t('common.cancel', 'Cancelar')}
            </Button>
            <Button
              type="button"
              onClick={handleConfirmCreateNewLaunch}
              disabled={isResettingLaunch}
              className="gap-2"
            >
              {isResettingLaunch ? <Loader2 className="size-4 animate-spin" /> : null}
              {t('myLaunchExt.createAndContinue', 'Criar e continuar')}
            </Button>
          </div>
        </div>
      </Dialog>

      <Dialog
        open={resetConfirmOpen}
        onOpenChange={setResetConfirmOpen}
        title={t('myLaunchExt.resetLaunchConfirmTitle', 'Resetar lançamento?')}
        description={t('myLaunchExt.resetLaunchConfirmDesc', 'Todas as etapas preenchidas serão apagadas (nicho, plano, progresso). Você poderá recomeçar do zero.')}
        loading={isResettingLaunch}
        preventCloseOnLoading
      >
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => setResetConfirmOpen(false)}
            disabled={isResettingLaunch}
          >
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={handleConfirmResetLaunch}
            disabled={isResettingLaunch}
            className="gap-2 border-destructive text-destructive hover:bg-destructive/10"
          >
            {isResettingLaunch ? <Loader2 className="size-4 animate-spin" /> : null}
            {t('myLaunchExt.resetLaunchConfirm', 'Sim, resetar')}
          </Button>
        </div>
      </Dialog>

      {/* Modal de upgrade ao atingir limite de slots */}
      <UpgradeModal
        open={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        limitInfo={upgradeLimitInfo}
        onArchive={() => {
          // Rola para a lista de lançamentos onde o usuário pode arquivar
          const el = document.getElementById('launches-list')
          if (el) el.scrollIntoView({ behavior: 'smooth' })
        }}
      />
    </DashboardShell>
  )
}

export default function MyLaunchPage() {
  return (
    <Suspense fallback={
      <DashboardShell>
        <div className="flex min-h-[50vh] items-center justify-center">
          <Loader2 className="size-8 animate-spin text-muted-foreground" />
        </div>
      </DashboardShell>
    }>
      <MyLaunchPageContent />
    </Suspense>
  )
}
