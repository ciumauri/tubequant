'use client'

import {
  ChevronRight,
  ChevronLeft,
  Target,
  Clock,
  Globe,
  Zap,
  Lightbulb,
  Check,
  Loader2,
  Play,
  TrendingUp,
  DollarSign,
  Users,
  ClipboardList,
  ExternalLink,
} from 'lucide-react'
import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Progress } from '@/components/ui/progress'
import { Badge } from '@/components/ui/badge'
import {
  getRecommendations,
  generateContentPlan,
  getVideoFormatsBySubnicheId,
  getSubnichesByNicheId,
  getScrapedNiches,
  getScrapedSubniches,
  getNicheExampleChannels,
  getNicheRpmBenchmark,
  type RecommendationRequest,
  type RecommendationResponse,
  type ContentPlanGenerationRequest,
  type ContentPlanGenerationResponse,
  type VideoFormat,
  type NicheWithScore,
  type SubnicheWithScore,
  type ScrapedNicheItem,
  type ScrapedSubnicheItem,
} from '@/lib/api/starter'
import { getScrapedVideos, type ScrapedVideoItem } from '@/lib/api/dashboard'
import { toast } from '@/lib/utils/toast'

interface WizardStep {
  id: number
  title: string
  description: string
  icon: typeof Target
}

const wizardSteps: WizardStep[] = [
  {
    id: 1,
    title: 'Seu Objetivo',
    description: 'O que você quer alcançar com seu canal?',
    icon: Target,
  },
  {
    id: 2,
    title: 'Tempo Disponível',
    description: 'Quanto tempo você pode dedicar por semana?',
    icon: Clock,
  },
  {
    id: 3,
    title: 'Localização',
    description: 'De onde você vai criar conteúdo?',
    icon: Globe,
  },
  {
    id: 4,
    title: 'Recomendações',
    description: 'Nichos perfeitos para você',
    icon: Lightbulb,
  },
  {
    id: 5,
    title: 'Escolher Subnicho',
    description: 'Refine sua escolha para melhor resultado',
    icon: Target,
  },
  {
    id: 6,
    title: 'Modelo de Vídeo',
    description: 'Formatos recomendados e checklist de otimização',
    icon: Play,
  },
  {
    id: 7,
    title: 'Plano de Conteúdo',
    description: 'Seu plano personalizado (7, 14 ou 30 dias)',
    icon: TrendingUp,
  },
]

const goals = [
  { value: 'income', label: 'Renda Extra', icon: DollarSign, description: 'Gerar renda com o canal' },
  { value: 'growth', label: 'Crescimento', icon: TrendingUp, description: 'Aumentar base de inscritos' },
  { value: 'engagement', label: 'Engajamento', icon: Users, description: 'Criar comunidade ativa' },
]

const timeOptions = [
  { value: 'low', label: '1-5 horas/semana', description: 'Pouco tempo disponível' },
  { value: 'medium', label: '6-15 horas/semana', description: 'Tempo moderado' },
  { value: 'high', label: '16+ horas/semana', description: 'Tempo integral' },
]

const countries = [
  { value: 'BR', label: 'Brasil' },
  { value: 'US', label: 'Estados Unidos' },
  { value: 'PT', label: 'Portugal' },
  { value: 'ES', label: 'Espanha' },
  { value: 'MX', label: 'México' },
  { value: 'AR', label: 'Argentina' },
  { value: 'CO', label: 'Colômbia' },
  { value: 'PE', label: 'Peru' },
  { value: 'CL', label: 'Chile' },
  { value: 'OTHER', label: 'Outro' },
]

const experienceLevels = [
  { value: 'beginner', label: 'Iniciante', description: 'Nunca criou conteúdo' },
  { value: 'intermediate', label: 'Intermediário', description: 'Já tem alguma experiência' },
  { value: 'advanced', label: 'Avançado', description: 'Criador experiente' },
]

export type StarterWizardTestState = {
  step?: number
  country?: string
  language?: string
  experienceLevel?: string
  timeAvailable?: string
  goal?: 'income' | 'growth' | 'engagement'
  scrapedNiches?: ScrapedNicheItem[]
  recommendations?: RecommendationResponse | null
}

export function StarterWizard(props?: { testInitialState?: StarterWizardTestState }) {
  const testState = props?.testInitialState
  const router = useRouter()
  const [currentStep, setCurrentStep] = useState(testState?.step ?? 1)
  const [isGenerating, setIsGenerating] = useState(false)
  const [recommendations, setRecommendations] = useState<RecommendationResponse | null>(testState?.recommendations ?? null)
  const [selectedNiche, setSelectedNiche] = useState<string | number | null>(null)
  const [selectedSubniche, setSelectedSubniche] = useState<number | null>(null)
  const [contentPlan, setContentPlan] = useState<ContentPlanGenerationResponse | null>(null)
  const [formats, setFormats] = useState<VideoFormat[]>([])
  const [scrapedNiches, setScrapedNiches] = useState<ScrapedNicheItem[]>(testState?.scrapedNiches ?? [])
  const [scrapedSubniches, setScrapedSubniches] = useState<ScrapedSubnicheItem[]>([])
  const [subnichesForSelectedNiche, setSubnichesForSelectedNiche] = useState<SubnicheWithScore[]>([])
  const [loadingNiches, setLoadingNiches] = useState(!testState?.scrapedNiches)

  useEffect(() => {
    if (currentStep === 6 && selectedSubniche !== null) {
      getVideoFormatsBySubnicheId(selectedSubniche)
        .then((r) => setFormats(r.formats ?? []))
        .catch(() => setFormats([]))
    }
  }, [currentStep, selectedSubniche])

  useEffect(() => {
    if (testState?.scrapedNiches) {
      setLoadingNiches(false)
      return
    }
    getScrapedNiches()
      .then((niches) => {
        setScrapedNiches(niches)
        setLoadingNiches(false)
      })
      .catch(() => {
        setLoadingNiches(false)
      })
  }, [])

  useEffect(() => {
    if (selectedNiche === null) {
      setSubnichesForSelectedNiche([])
      setScrapedSubniches([])
      return
    }
    // Fluxo API real: nicho com id numérico → subnichos via Starter API
    if (typeof selectedNiche === 'number') {
      getSubnichesByNicheId(selectedNiche)
        .then((r) => setSubnichesForSelectedNiche(r.subniches ?? []))
        .catch(() => setSubnichesForSelectedNiche([]))
      return
    }
    // Fallback: fluxo com scraped (nome/source como id)
    const selectedNicheIndex = scrapedNiches.findIndex((n) => n.source === selectedNiche)
    if (selectedNicheIndex >= 0) {
      getScrapedSubniches(selectedNicheIndex)
        .then((subnichesResponse) => {
          const subnichesData = subnichesResponse.subniches ?? []
          const subnichesForNiche = subnichesData.filter(
            (s: ScrapedSubnicheItem) => s.parent_niche === selectedNiche
          )
          const mapped = subnichesForNiche.map((s: ScrapedSubnicheItem, index: number) => ({
            id: index + 1000,
            name: s.source.replace(`${selectedNiche} › `, ''),
            source: s.source,
            parent_niche: selectedNiche,
            video_count: s.video_count
          }))
          setScrapedSubniches(mapped)
        })
        .catch(() => setScrapedSubniches([]))
    } else {
      setScrapedSubniches([])
    }
  }, [selectedNiche, scrapedNiches])

  // Form data — sem valor inicial para obrigar conclusão de cada passo
  const [goal, setGoal] = useState<'income' | 'growth' | 'engagement' | undefined>(testState?.goal ?? undefined)
  const [timeAvailable, setTimeAvailable] = useState<string>(testState?.timeAvailable ?? '')
  const [country, setCountry] = useState<string>(testState?.country ?? '')
  const [language, setLanguage] = useState<string>(testState?.language ?? '')
  const [experienceLevel, setExperienceLevel] = useState<string>(testState?.experienceLevel ?? '')
  const [periodDays, setPeriodDays] = useState<7 | 14 | 30>(7)
  const [exampleChannels, setExampleChannels] = useState<string[]>([])
  const [rpmBenchmark, setRpmBenchmark] = useState<number | null>(null)

  const currentNicheName =
    selectedNiche === null
      ? null
      : typeof selectedNiche === 'number'
        ? recommendations?.niches?.find((n) => n.id === selectedNiche)?.name ?? null
        : String(selectedNiche)

  useEffect(() => {
    if (currentStep !== 6 || !currentNicheName) {
      setExampleChannels([])
      setRpmBenchmark(null)
      return
    }
    getNicheExampleChannels(currentNicheName)
      .then((r) => setExampleChannels(r.example_channels ?? []))
      .catch(() => setExampleChannels([]))
    getNicheRpmBenchmark(currentNicheName)
      .then((r) => setRpmBenchmark(r?.rpm_usd ?? null))
      .catch(() => setRpmBenchmark(null))
  }, [currentStep, currentNicheName])

  const canProceed = () => {
    switch (currentStep) {
      case 1:
        return goal !== undefined
      case 2:
        return timeAvailable !== ''
      case 3:
        return country !== '' && language !== ''
      case 4:
        return selectedNiche !== null
      case 5:
        return selectedSubniche !== null
      case 6:
        return true
      case 7:
        return contentPlan !== null
      default:
        return false
    }
  }

  const nextStep = async () => {
    if (currentStep === 3 && !recommendations) {
      await generateRecommendations()
      return
    }
    if (currentStep === 6 && selectedNiche !== null) {
      await createContentPlan()
      return
    }
    if (currentStep === 7) {
      toast.success('Plano criado com sucesso!', {
        description: 'Você será redirecionado para seus planos de conteúdo.',
      })
      router.push('/dashboard/content-plans')
      return
    }
    setCurrentStep(currentStep + 1)
  }

  const createContentPlan = async () => {
    if (selectedNiche == null) {
      throw new Error('Nenhum nicho selecionado')
    }
    setIsGenerating(true)
    try {
      // Backend espera niche_id como nome do nicho (get_by_name)
      const nicheName =
        recommendations?.niches?.find((n) => n.id === selectedNiche)?.name ?? String(selectedNiche)
      const request: ContentPlanGenerationRequest = {
        niche_id: nicheName,
        subniche_id: selectedSubniche ?? undefined,
        period_days: periodDays,
        goal: goal as 'income' | 'growth' | 'engagement',
        time_available_hours: timeAvailableHours,
        format: 'mixed',
        effort: '15min'
      }
      const res = await generateContentPlan(request)
      setContentPlan(res)
      setCurrentStep(7)
      toast.success('Plano gerado!', { description: `Seu plano de ${periodDays} dias foi criado.` })
    } catch (err) {
      toast.error('Erro ao gerar plano', {
        description: err instanceof Error ? err.message : 'Tente novamente.',
      })
    } finally {
      setIsGenerating(false)
    }
  }

  const prevStep = () => {
    if (currentStep > 1) {
      setCurrentStep(currentStep - 1)
    }
  }

  const timeAvailableHours = timeAvailable === 'low' ? 5 : timeAvailable === 'medium' ? 15 : 30

  const generateRecommendations = async () => {
    setIsGenerating(true)
    setSubnichesForSelectedNiche([])
    setSelectedNiche(null)
    setSelectedSubniche(null)
    try {
      const request: RecommendationRequest = {
        goal,
        time_available: timeAvailable as 'low' | 'medium' | 'high',
        country: country || undefined,
        language: language || undefined,
        experience_level: (experienceLevel || 'beginner') as 'beginner' | 'intermediate' | 'advanced'
      }
      const response = await getRecommendations(request)
      setRecommendations(response)
      setCurrentStep(4)
      const count = (response.niches?.length ?? 0) + (response.subniches?.length ?? 0)
      toast.success('Recomendações geradas!', {
        description: count > 0 ? `Encontramos ${response.niches?.length ?? 0} nichos para você.` : 'Recomendações carregadas.',
      })
    } catch (error) {
      toast.error('Erro ao gerar recomendações', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    } finally {
      setIsGenerating(false)
    }
  }

  const renderStepContent = () => {
    switch (currentStep) {
      case 1:
        return (
          <div className="space-y-6">
            <RadioGroup 
              value={goal} 
              onValueChange={(value) => setGoal(value as 'income' | 'growth' | 'engagement')} 
              className="space-y-4"
            >
              {goals.map((g) => (
                <div key={g.value} className="flex items-center gap-3">
                  <RadioGroupItem value={g.value} id={g.value} />
                  <Label htmlFor={g.value} className="flex flex-1 cursor-pointer flex-col gap-0.5">
                    <span className="flex items-center gap-2 font-medium text-foreground">
                      <g.icon className="size-4 shrink-0" />
                      {g.label}
                    </span>
                    <span className="text-sm text-foreground-subtle">{g.description}</span>
                  </Label>
                </div>
              ))}
            </RadioGroup>
          </div>
        )

      case 2:
        return (
          <div className="space-y-6">
            <RadioGroup value={timeAvailable} onValueChange={setTimeAvailable} className="space-y-4">
              {timeOptions.map((option) => (
                <div key={option.value} className="flex items-center gap-3">
                  <RadioGroupItem value={option.value} id={option.value} />
                  <Label htmlFor={option.value} className="flex flex-1 cursor-pointer flex-col gap-0.5">
                    <span className="font-medium text-foreground">{option.label}</span>
                    <span className="text-sm text-foreground-subtle">{option.description}</span>
                  </Label>
                </div>
              ))}
            </RadioGroup>
          </div>
        )

      case 3:
        return (
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="space-y-2">
                <Label htmlFor="country">País</Label>
                <Select value={country || undefined} onValueChange={(v) => setCountry(v ?? '')}>
                  <SelectTrigger id="country">
                    <SelectValue placeholder="Selecione seu país" />
                  </SelectTrigger>
                  <SelectContent>
                    {countries.map((c) => (
                      <SelectItem key={c.value} value={c.value}>
                        {c.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="language">Idioma principal</Label>
                <Select value={language || undefined} onValueChange={(v) => setLanguage(v ?? '')}>
                  <SelectTrigger id="language">
                    <SelectValue placeholder="Selecione o idioma" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="pt-BR">Português (Brasil)</SelectItem>
                    <SelectItem value="pt-PT">Português (Portugal)</SelectItem>
                    <SelectItem value="es-ES">Espanhol</SelectItem>
                    <SelectItem value="en-US">Inglês (EUA)</SelectItem>
                    <SelectItem value="en-GB">Inglês (UK)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="experience">Nível de experiência</Label>
              <Select value={experienceLevel || undefined} onValueChange={(v) => setExperienceLevel(v ?? '')}>
                <SelectTrigger id="experience">
                  <SelectValue placeholder="Selecione seu nível" />
                </SelectTrigger>
                <SelectContent>
                  {experienceLevels.map((level) => (
                    <SelectItem key={level.value} value={level.value}>
                      {level.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
        )

      case 4:
        return (
          <div className="space-y-6">
            {recommendations && (
              <>
                <div className="bg-linear-to-r from-blue-50 to-purple-50 dark:from-blue-900/20 dark:to-purple-900/20 p-6 rounded-lg">
                  <h3 className="font-semibold text-lg mb-2">
                    {recommendations.total_results > 0
                      ? `${recommendations.total_results} nichos encontrados para você!`
                      : 'Recomendações'}
                  </h3>
                  <p className="text-muted-foreground">
                    Baseado nos seus filtros: {Object.values(recommendations.filters_applied || {}).filter(Boolean).join(', ') || 'objetivo, tempo e localização'}
                  </p>
                </div>

                <div className="grid gap-4">
                  <h4 className="font-medium">Escolha um Nicho</h4>
                  {!recommendations.niches?.length ? (
                    <p className="text-sm text-muted-foreground">
                      Nenhum nicho com score disponível no momento. Execute o worker de recomendações ou confira os filtros.
                    </p>
                  ) : (
                    recommendations.niches.map((niche) => (
                      <div
                        key={niche.id}
                        role="button"
                        tabIndex={0}
                        onClick={() => setSelectedNiche(niche.id)}
                        onKeyDown={(e) => e.key === 'Enter' && setSelectedNiche(niche.id)}
                        className={cn(
                          'cursor-pointer rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20',
                          selectedNiche === niche.id && 'ring-2 ring-brand bg-primary-glow'
                        )}
                      >
                        <div className="flex items-start justify-between">
                          <div className="flex-1">
                            <h5 className="font-medium">{niche.name}</h5>
                            {(niche.score != null || niche.growth_score != null) && (
                              <div className="flex flex-wrap items-center gap-2 mt-2">
                                {niche.score != null && (
                                  <Badge variant="secondary">Score: {niche.score.toFixed(1)}</Badge>
                                )}
                                {niche.growth_score != null && (
                                  <Badge variant="outline">Crescimento: {niche.growth_score.toFixed(1)}</Badge>
                                )}
                                {niche.competition_score != null && (
                                  <Badge variant="outline">Competição: {niche.competition_score.toFixed(1)}</Badge>
                                )}
                                {niche.monetization_score != null && (
                                  <Badge variant="outline">Monetização: {niche.monetization_score.toFixed(1)}</Badge>
                                )}
                              </div>
                            )}
                          </div>
                          {selectedNiche === niche.id && <Check className="size-5 text-brand" />}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </>
            )}
          </div>
        )

      case 5: {
        const fromApi = typeof selectedNiche === 'number' && subnichesForSelectedNiche.length > 0
        const apiSubniches = subnichesForSelectedNiche
        const scrapedOnly = !fromApi ? scrapedSubniches.slice(0, 5) : []
        const empty = fromApi ? apiSubniches.length === 0 : scrapedOnly.length === 0
        return (
          <div className="space-y-6">
            <h3 className="font-medium">Escolha um Subnicho</h3>
            {empty ? (
              <p className="text-sm text-muted-foreground">Nenhum subnicho disponível para este nicho.</p>
            ) : fromApi ? (
              apiSubniches.map((sub) => (
                <div
                  key={sub.id}
                  role="button"
                  tabIndex={0}
                  onClick={() => setSelectedSubniche(sub.id)}
                  onKeyDown={(e) => e.key === 'Enter' && setSelectedSubniche(sub.id)}
                  className={cn(
                    'cursor-pointer rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20',
                    selectedSubniche === sub.id && 'ring-2 ring-brand bg-primary-glow'
                  )}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <h5 className="font-medium">{sub.name}</h5>
                      {(sub.score != null || sub.growth_score != null) && (
                        <div className="flex items-center gap-2 mt-2">
                          {sub.score != null && <Badge variant="secondary">Score: {sub.score.toFixed(1)}</Badge>}
                          {sub.growth_score != null && <Badge variant="outline">Crescimento: {sub.growth_score.toFixed(1)}</Badge>}
                        </div>
                      )}
                    </div>
                    {selectedSubniche === sub.id && <Check className="size-5 text-brand" />}
                  </div>
                </div>
              ))
            ) : (
              scrapedOnly.map((s) => (
                <div
                  key={s.id ?? s.source}
                  role="button"
                  tabIndex={0}
                  onClick={() => s.id != null && setSelectedSubniche(s.id)}
                  onKeyDown={(e) => e.key === 'Enter' && s.id != null && setSelectedSubniche(s.id)}
                  className={cn(
                    'cursor-pointer rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20',
                    selectedSubniche === s.id && 'ring-2 ring-brand bg-primary-glow'
                  )}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <h5 className="font-medium">{s.name}</h5>
                      <p className="text-sm text-muted-foreground">{s.parent_niche}</p>
                      {s.video_count != null && <Badge variant="outline" className="mt-1">{s.video_count} vídeos</Badge>}
                    </div>
                    {selectedSubniche === s.id && <Check className="size-5 text-brand" />}
                  </div>
                </div>
              ))
            )}
          </div>
        )
      }

      case 6:
        const periodOptions: { value: 7 | 14 | 30; label: string }[] = [
          { value: 7, label: '7 dias' },
          { value: 14, label: '14 dias' },
          { value: 30, label: '30 dias' },
        ]
        const formatList = formats.length > 0
          ? formats.map((f, idx) => (
              <div key={f.id ?? idx} className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
                <div className="flex items-start gap-3">
                  <div className="text-2xl">🎬</div>
                  <div>
                    <h4 className="font-medium text-foreground">{f.name}</h4>
                    <p className="text-sm text-foreground-subtle">
                      {f.recommended_duration_seconds ? `${Math.round(f.recommended_duration_seconds / 60)} min` : 'Formato recomendado'}
                    </p>
                  </div>
                </div>
              </div>
            ))
          : [
              { title: 'Tutorial Rápido', desc: '5-10 minutos, direto ao ponto', icon: '⚡' },
              { title: 'Análise Profunda', desc: '15-20 minutos, conteúdo detalhado', icon: '📚' },
              { title: 'Entrevista', desc: '20-30 minutos, conversa com especialistas', icon: '🎤' },
            ].map((format, idx) => (
              <div key={idx} className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
                <div className="flex items-start gap-3">
                  <div className="text-2xl">{format.icon}</div>
                  <div>
                    <h4 className="font-medium text-foreground">{format.title}</h4>
                    <p className="text-sm text-foreground-subtle">{format.desc}</p>
                  </div>
                </div>
              </div>
            ))
        return (
          <div className="space-y-6">
            <div>
              <p className="mb-2 font-medium text-foreground">Duração do plano</p>
              <div className="flex flex-wrap gap-2">
                {periodOptions.map((opt) => (
                  <Button
                    key={opt.value}
                    type="button"
                    variant={periodDays === opt.value ? 'default' : 'outline'}
                    size="sm"
                    onClick={() => setPeriodDays(opt.value)}
                  >
                    {opt.label}
                  </Button>
                ))}
              </div>
            </div>
            {(exampleChannels.length > 0 || rpmBenchmark != null) && (
              <div className="rounded-xl border border-border bg-surface-raised p-4">
                {rpmBenchmark != null && rpmBenchmark > 0 && (
                  <p className="text-sm text-foreground-subtle mb-2">
                    <span className="font-medium text-foreground">RPM típico neste nicho:</span>{' '}
                    <Badge variant="secondary">${rpmBenchmark.toFixed(2)} / 1k views</Badge>
                    <span className="text-foreground-subtle ml-1">(referência do mercado)</span>
                  </p>
                )}
                {exampleChannels.length > 0 && (
                <>
                <h3 className="font-medium text-foreground mb-2">Canais de referência neste nicho</h3>
                <p className="text-sm text-foreground-subtle mb-2">Confira canais que já atuam nessa área para inspiração.</p>
                <ul className="flex flex-wrap gap-2">
                  {exampleChannels.map((url, i) => (
                    <li key={i}>
                      <a
                        href={url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded-md bg-muted px-2 py-1 text-sm text-foreground hover:bg-brand/10 hover:text-brand"
                      >
                        <ExternalLink className="size-3.5" />
                        Canal {i + 1}
                      </a>
                    </li>
                  ))}
                </ul>
                </>
                )}
              </div>
            )}

            <h3 className="font-medium">Formatos de Vídeo Recomendados</h3>
            <div className="grid gap-4">{formatList}</div>

            <div className="rounded-xl border border-border bg-surface-raised p-4 mt-6">
              <h4 className="font-medium text-foreground flex items-center gap-2 mb-3">
                <ClipboardList className="size-4 text-brand" />
                Checklist de otimização do vídeo
              </h4>
              <p className="text-sm text-foreground-subtle mb-4">
                Use esta lista ao publicar cada vídeo para melhor desempenho no YouTube.
              </p>
              <div className="grid gap-4 sm:grid-cols-1 md:grid-cols-2 text-sm">
                <div>
                  <p className="font-medium text-foreground mb-1">Título</p>
                  <ul className="space-y-1 text-foreground-subtle">
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Encontrar 3 títulos de vídeos populares relevantes</li>
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Deixar clicável e fácil de entender</li>
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Incluir palavras-chave quando fizer sentido</li>
                  </ul>
                </div>
                <div>
                  <p className="font-medium text-foreground mb-1">Tags</p>
                  <ul className="space-y-1 text-foreground-subtle">
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Tag do título</li>
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Tags específicas do vídeo</li>
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Tags da categoria e palavra-chave do canal</li>
                  </ul>
                </div>
                <div>
                  <p className="font-medium text-foreground mb-1">Descrição</p>
                  <ul className="space-y-1 text-foreground-subtle">
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Parágrafo explicando o vídeo e palavras-chave</li>
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Links para 1–3 vídeos/playlists relacionados</li>
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Link do canal e de inscrição</li>
                  </ul>
                </div>
                <div>
                  <p className="font-medium text-foreground mb-1">End screens</p>
                  <ul className="space-y-1 text-foreground-subtle">
                    <li className="flex items-start gap-2"><Check className="size-3.5 mt-0.5 shrink-0 text-brand" /> Adicionar ao menos um elemento (vídeo ou playlist)</li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        )

      case 7:
        const planData = contentPlan?.plan?.plan_json
          ? (() => { try { return JSON.parse(contentPlan.plan.plan_json) } catch { return null } })()
          : null
        const dailyTasks = planData?.daily_tasks ?? [
          'Pesquisar tópicos populares', 'Escrever roteiro', 'Gravar vídeo', 'Editar e publicar', 'Promover nas redes sociais'
        ]
        return (
          <div className="space-y-6">
            <h3 className="font-semibold text-foreground">Seu Plano de Conteúdo</h3>
            <div className="rounded-xl border border-border bg-surface-raised p-6">
              <div className="space-y-4">
                <div className="text-center">
                  <div className="text-4xl mb-2">🎯</div>
                  <h4 className="text-xl font-semibold text-foreground">
                    Plano de {contentPlan?.plan?.period_days ?? 7} dias criado!
                  </h4>
                  <p className="text-foreground-subtle">
                    {planData?.niche ? `Baseado em: ${planData.niche}` : recommendations?.niches.find(n => n.id === selectedNiche)?.name}
                  </p>
                  {contentPlan && (
                    <div className="flex flex-wrap justify-center gap-2 mt-2">
                      <Badge variant="secondary">~{contentPlan.estimated_videos} vídeos</Badge>
                      <Badge variant="outline">{contentPlan.difficulty_level}</Badge>
                      <Badge variant="outline">{contentPlan.success_probability.toFixed(0)}% sucesso</Badge>
                    </div>
                  )}
                </div>
                <div className="border-t pt-4">
                  <h5 className="font-medium mb-3">Próximos passos:</h5>
                  <div className="space-y-2">
                    {dailyTasks.map((task: string, idx: number) => (
                      <div key={idx} className="flex items-center gap-2">
                        <div className="w-6 h-6 rounded-full bg-brand/10 flex items-center justify-center text-xs font-medium text-brand">
                          {idx + 1}
                        </div>
                        <span className="text-sm">{task}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        )

      default:
        return null
    }
  }

  const currentStepData = wizardSteps.find(step => step.id === currentStep)
  const CurrentIcon = currentStepData?.icon || Target

  return (
    <div
      data-slot="starter-wizard"
      className="flex min-w-0 max-w-4xl flex-col gap-6 md:mx-auto"
    >
      {/* Progress */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-sm text-foreground-subtle">
          <span>Passo {currentStep} de {wizardSteps.length}</span>
          <span className="font-medium text-foreground">{Math.round((currentStep / wizardSteps.length) * 100)}%</span>
        </div>
        <Progress value={(currentStep / wizardSteps.length) * 100} className="h-2" />
      </div>

      {/* Step Navigation */}
      <div className="flex items-center justify-center gap-2">
        {wizardSteps.map((step) => (
          <div
            key={step.id}
            className={cn(
              "flex items-center justify-center w-10 h-10 rounded-full border-2 transition-colors",
              step.id === currentStep
                ? "border-brand bg-brand text-brand-foreground"
                : step.id < currentStep
                ? "border-green-500 bg-green-500 text-white"
                : "border-muted bg-muted text-muted-foreground"
            )}
          >
            {step.id < currentStep ? (
              <Check className="h-5 w-5" />
            ) : (
              <step.icon className="h-5 w-5" />
            )}
          </div>
        ))}
      </div>

      {/* Current Step */}
      <div
        className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300"
        data-slot="starter-wizard-step"
      >
        <div className="flex items-center gap-2">
          <CurrentIcon className="size-5 text-brand" />
          <h3 className="font-semibold text-foreground">{currentStepData?.title}</h3>
        </div>
        <p className="mt-1 text-sm text-foreground-subtle">{currentStepData?.description}</p>
        <div className="mt-6">
          {isGenerating ? (
            <div className="flex flex-col items-center justify-center py-12 space-y-4">
              <Loader2 className="size-8 animate-spin text-brand" />
              <p className="text-foreground-subtle">Analisando seu perfil...</p>
              <p className="text-sm text-foreground-subtle">
                Isso pode levar até 30 segundos
              </p>
            </div>
          ) : (
            renderStepContent()
          )}
        </div>
      </div>

      {/* Navigation Buttons */}
      <div className="flex flex-col gap-2">
        {!canProceed() && !isGenerating && currentStep < 7 && (
          <p className="text-center text-sm text-foreground-subtle">
            Conclua este passo para avançar.
          </p>
        )}
        <div className="flex items-center justify-between">
          <Button
            variant="outline"
            onClick={prevStep}
            disabled={currentStep === 1 || isGenerating}
          >
            <ChevronLeft className="h-4 w-4 mr-2" />
            Anterior
          </Button>

          <Button
            onClick={nextStep}
            disabled={!canProceed() || isGenerating}
            className="min-w-[120px]"
          >
          {isGenerating ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Gerando...
            </>
          ) : currentStep === 3 ? (
            <>
              <Lightbulb className="h-4 w-4 mr-2" />
              Ver Recomendações
            </>
          ) : currentStep === 4 ? (
            <>
              <Target className="h-4 w-4 mr-2" />
              Escolher Nicho
            </>
          ) : currentStep === 5 ? (
            <>
              <Target className="h-4 w-4 mr-2" />
              Escolher Subnicho
            </>
          ) : currentStep === 6 ? (
            <>
              <Play className="h-4 w-4 mr-2" />
              Gerar meu plano
            </>
          ) : currentStep === 7 ? (
            <>
              <TrendingUp className="h-4 w-4 mr-2" />
              {contentPlan?.plan?.id ? 'Abrir meu plano' : 'Concluir'}
            </>
          ) : (
            <>
              Próximo
              <ChevronRight className="h-4 w-4 ml-2" />
            </>
          )}
        </Button>
        </div>
      </div>
    </div>
  )
}
