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
  Rocket,
  TrendingUp,
  DollarSign,
  Users,
  ExternalLink,
  Search,
} from 'lucide-react'
import { useState, useEffect } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Progress } from '@/components/ui/progress'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import {
  getRecommendations,
  getVideoFormatsBySubnicheId,
  getSubnichesByNicheId,
  getNiches,
  getNicheIntelligence,
  getSubnicheIntelligence,
  saveLaunchStateNiche,
  type RecommendationRequest,
  type NicheIntelligenceResponse,
  type RecommendationResponse,
  type VideoFormat,
  type NicheWithScore,
  type SubnicheWithScore,
} from '@/lib/api/starter'
import { toast } from '@/lib/utils/toast'
import { translateNicheName, t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'

interface WizardStep {
  id: number
  title: string
  description: string
  icon: typeof Target
}

const wizardSteps: WizardStep[] = [
  { id: 1, title: '', description: '', icon: Target },
  { id: 2, title: '', description: '', icon: Clock },
  { id: 3, title: '', description: '', icon: Globe },
  { id: 4, title: '', description: '', icon: Lightbulb },
  { id: 5, title: '', description: '', icon: Target },
  { id: 6, title: '', description: '', icon: Play },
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
  recommendations?: RecommendationResponse | null
  selectedNiche?: number | null
  selectedSubniche?: number | null
}

export function StarterWizard(props?: { testInitialState?: StarterWizardTestState }) {
  const testState = props?.testInitialState
  useLocale()
  const router = useRouter()
  const searchParams = useSearchParams()
  const launchId = searchParams.get('launch_id')
  const [currentStep, setCurrentStep] = useState(testState?.step ?? 1)
  const [isGenerating, setIsGenerating] = useState(false)
  const [recommendations, setRecommendations] = useState<RecommendationResponse | null>(testState?.recommendations ?? null)
  const [selectedNiche, setSelectedNiche] = useState<number | null>(testState?.selectedNiche ?? null)
  const [selectedSubniche, setSelectedSubniche] = useState<number | null>(testState?.selectedSubniche ?? null)
  const [formats, setFormats] = useState<VideoFormat[]>([])
  const [subnichesForSelectedNiche, setSubnichesForSelectedNiche] = useState<SubnicheWithScore[]>([])
  const [allNichesFallback, setAllNichesFallback] = useState<NicheWithScore[]>([])
  const [subnicheSearch, setSubnicheSearch] = useState('')

  useEffect(() => {
    if (currentStep !== 6 || selectedSubniche === null) return
    getVideoFormatsBySubnicheId(selectedSubniche)
      .then((r) => setFormats(r.formats ?? []))
      .catch(() => setFormats([]))
  }, [currentStep, selectedSubniche])

  useEffect(() => {
    if (selectedNiche === null) {
      setSubnichesForSelectedNiche([])
      setSubnicheSearch('')
      return
    }
    if (typeof selectedNiche === 'number') {
      getSubnichesByNicheId(selectedNiche, { limit: 300 })
        .then((r) => setSubnichesForSelectedNiche(r.subniches ?? []))
        .catch(() => setSubnichesForSelectedNiche([]))
    }
  }, [selectedNiche])

  // Form data — pré-selecionado com valores padrão para o Brasil
  const [goal, setGoal] = useState<'income' | 'growth' | 'engagement' | undefined>(testState?.goal ?? 'income')
  const [timeAvailable, setTimeAvailable] = useState<string>(testState?.timeAvailable ?? 'medium')
  const [country, setCountry] = useState<string>(testState?.country ?? 'BR')
  const [language, setLanguage] = useState<string>(testState?.language ?? 'pt-BR')
  const [experienceLevel, setExperienceLevel] = useState<string>(testState?.experienceLevel ?? 'beginner')
  const [exampleChannels, setExampleChannels] = useState<string[]>([])
  const [exampleChannelsWithName, setExampleChannelsWithName] = useState<Array<{ name?: string; url: string }>>([])
  const [rpmBenchmark, setRpmBenchmark] = useState<number | null>(null)

  useEffect(() => {
    if (currentStep !== 6 || selectedNiche === null) {
      setExampleChannels([])
      setExampleChannelsWithName([])
      setRpmBenchmark(null)
      return
    }
    const fetchIntelligence = selectedSubniche !== null
      ? getSubnicheIntelligence(selectedSubniche)
      : getNicheIntelligence(selectedNiche)
    fetchIntelligence
      .then((r: NicheIntelligenceResponse) => {
        setRpmBenchmark(r.rpm_benchmark ?? null)
        setExampleChannelsWithName(r.example_channels ?? [])
        setExampleChannels((r.example_channels ?? []).map((c) => (typeof c === 'string' ? c : c.url)))
      })
      .catch(() => {
        setRpmBenchmark(null)
        setExampleChannelsWithName([])
        setExampleChannels([])
      })
  }, [currentStep, selectedNiche, selectedSubniche])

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
        return subnichesForSelectedNiche.length === 0 || selectedSubniche !== null
      case 6:
        return true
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
      await goToLaunch()
      return
    }
    setCurrentStep(currentStep + 1)
  }

  /** Salva o nicho escolhido e redireciona para Meu Lançamento (não cria plano de conteúdo). */
  const goToLaunch = async () => {
    if (selectedNiche == null || typeof selectedNiche !== 'number') {
      toast.error(t('starterExt.noNicheSelected', 'Nenhum nicho selecionado'))
      return
    }
    setIsGenerating(true)
    try {
      await saveLaunchStateNiche(selectedNiche, selectedSubniche ?? undefined)
      toast.success(t('starterExt.nicheSaved', 'Nicho salvo!'), { description: t('starterExt.redirectingLaunch', 'Redirecionando para Meu Lançamento...') })
      router.push('/dashboard/my-launch')
    } catch (err) {
      toast.error(t('starterWizard.saveError', 'Erro ao salvar'), {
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
    setAllNichesFallback([])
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
      if (!response.niches?.length) {
        getNiches({ limit: 200, sort_by: 'name', order: 'asc' })
          .then((r) => setAllNichesFallback(r.niches ?? []))
          .catch(() => setAllNichesFallback([]))
      }
      setCurrentStep(4)
      const count = (response.niches?.length ?? 0) + (response.subniches?.length ?? 0)
      toast.success(t('starterExt.recommendationsGenerated', 'Recomendações geradas!'), {
        description: count > 0 ? `Encontramos ${response.niches?.length ?? 0} nichos para você.` : 'Carregando lista de nichos...',
      })
    } catch (error) {
      toast.error(t('starterExt.recommendationsError', 'Erro ao gerar recomendações'), {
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
                      {t(g.value === 'income' ? 'starterWizard.goalIncome' : g.value === 'growth' ? 'starterWizard.goalGrowth' : 'starterWizard.goalEngagement', g.label)}
                    </span>
                    <span className="text-sm text-foreground-subtle">{t(g.value === 'income' ? 'starterWizard.goalIncomeDesc' : g.value === 'growth' ? 'starterWizard.goalGrowthDesc' : 'starterWizard.goalEngagementDesc', g.description)}</span>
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
                    <span className="font-medium text-foreground">{t(option.value === 'low' ? 'starterWizard.timeLow' : option.value === 'medium' ? 'starterWizard.timeMedium' : 'starterWizard.timeHigh', option.label)}</span>
                    <span className="text-sm text-foreground-subtle">{t(option.value === 'low' ? 'starterWizard.timeLowDesc' : option.value === 'medium' ? 'starterWizard.timeMediumDesc' : 'starterWizard.timeHighDesc', option.description)}</span>
                  </Label>
                </div>
              ))}
            </RadioGroup>
          </div>
        )

      case 3:
        return (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="country">{t('starterExt.country', 'País')}</Label>
                <Select value={country || undefined} onValueChange={(v) => setCountry(v ?? '')}>
                  <SelectTrigger id="country">
                    <SelectValue placeholder={t('starterWizard.countryPlaceholder', 'Selecione seu país')} />
                  </SelectTrigger>
                  <SelectContent>
                    {countries.map((c) => (
                      <SelectItem key={c.value} value={c.value}>
                        {t(`starterExt.country${c.value}` as 'starterExt.countryBR', c.label)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="language">{t('starterExt.primaryLanguage', 'Idioma principal')}</Label>
                <Select value={language || undefined} onValueChange={(v) => setLanguage(v ?? '')}>
                  <SelectTrigger id="language">
                    <SelectValue placeholder={t('starterWizard.languagePlaceholder', 'Selecione o idioma')} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="pt-BR">{t('starterExt.langPtBrFull', 'Português (Brasil)')}</SelectItem>
                    <SelectItem value="pt-PT">{t('starterExt.langPtPtFull', 'Português (Portugal)')}</SelectItem>
                    <SelectItem value="es-ES">{t('starterExt.langEs', 'Espanhol')}</SelectItem>
                    <SelectItem value="en-US">{t('starterExt.langEnUs', 'Inglês (EUA)')}</SelectItem>
                    <SelectItem value="en-GB">{t('starterExt.langEnGb', 'Inglês (UK)')}</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="experience">{t('starterExt.experienceLabel', 'Nível de experiência')}</Label>
              <Select value={experienceLevel || undefined} onValueChange={(v) => setExperienceLevel(v ?? '')}>
                <SelectTrigger id="experience">
                  <SelectValue placeholder={t('starterWizard.levelPlaceholder', 'Selecione seu nível')} />
                </SelectTrigger>
                <SelectContent>
                  {experienceLevels.map((level) => (
                    <SelectItem key={level.value} value={level.value}>
                      {t(level.value === 'beginner' ? 'starterWizard.experienceBeginner' : level.value === 'intermediate' ? 'starterWizard.experienceIntermediate' : 'starterWizard.experienceAdvanced', level.label)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
        )

      case 4: {
        const rawNiches = recommendations?.niches?.length ? recommendations.niches : allNichesFallback
        const nichesToShow = [...rawNiches].sort((a, b) =>
          (a.name || '').localeCompare(b.name || '', undefined, { sensitivity: 'base' })
        )
        return (
          <div className="space-y-6">
            {recommendations && (
              <>
                <div className="rounded-lg border border-border bg-surface-raised p-6">
                  <h3 className="font-semibold text-lg mb-2">
                    {nichesToShow.length > 0
                      ? t('starterExt.nichesAvailable', '{{count}} nichos disponíveis (com score e RPM do banco)').replace('{{count}}', String(nichesToShow.length))
                      : t('starterExt.loadingNiches', 'Carregando nichos...')}
                  </h3>
                  <p className="text-muted-foreground text-sm">
                    {t('starterExt.basedOnFilters', 'Baseado nos seus filtros:')} {Object.values(recommendations.filters_applied || {}).filter(Boolean).join(', ') || t('starterExt.goalTimeLocation', 'objetivo, tempo e localização')}
                  </p>
                </div>

                <div className="grid gap-4">
                  <h4 className="font-medium">{t('starterExt.chooseNiche', 'Escolha um Nicho')}</h4>
                  {nichesToShow.length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      {t('starterExt.noNicheWithScore', 'Nenhum nicho com score no momento. Confira os filtros ou tente novamente.')}
                    </p>
                  ) : (
                    nichesToShow.map((niche) => (
                      <div
                        key={niche.id}
                        role="button"
                        tabIndex={0}
                        onClick={() => setSelectedNiche(typeof niche.id === 'number' ? niche.id : Number(niche.id))}
                        onKeyDown={(e) =>
                          e.key === 'Enter' &&
                          setSelectedNiche(typeof niche.id === 'number' ? niche.id : Number(niche.id))
                        }
                        className={cn(
                          'cursor-pointer rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20',
                          selectedNiche === Number(niche.id) && 'ring-2 ring-brand bg-primary-glow'
                        )}
                      >
                        <div className="flex items-start justify-between">
                          <div className="flex-1">
                            <h5 className="font-medium">{translateNicheName(niche.name)}</h5>
                            <div className="flex flex-wrap items-center gap-2 mt-2">
                              {niche.score != null && (
                                <Badge variant="secondary">{t('starterExt.scoreLabel', 'Score:')} {niche.score.toFixed(1)}</Badge>
                              )}
                              {niche.growth_score != null && (
                                <Badge variant="outline">{t('starterExt.growthLabel', 'Crescimento:')} {niche.growth_score.toFixed(1)}</Badge>
                              )}
                              {niche.competition_score != null && (
                                <Badge variant="outline">{t('starterExt.competitionLabel', 'Competição:')} {niche.competition_score.toFixed(1)}</Badge>
                              )}
                              {niche.monetization_score != null && (
                                <Badge variant="outline">{t('starterExt.monetizationLabel', 'Monetização:')} {niche.monetization_score.toFixed(1)}</Badge>
                              )}
                            </div>
                          </div>
                          {selectedNiche === Number(niche.id) && <Check className="size-5 text-brand" />}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </>
            )}
          </div>
        )
      }

      case 5: {
        const subnichesSorted = [...subnichesForSelectedNiche].sort((a, b) =>
          (a.name || '').localeCompare(b.name || '', undefined, { sensitivity: 'base' })
        )
        const searchLower = subnicheSearch.trim().toLowerCase()
        const subniches = searchLower
          ? subnichesSorted.filter((s) =>
              (s.name || '').toLowerCase().includes(searchLower) ||
              translateNicheName(s.name).toLowerCase().includes(searchLower)
            )
          : subnichesSorted
        return (
          <div className="space-y-6">
            <h3 className="font-medium">Escolha um Subnicho</h3>
            {subnichesForSelectedNiche.length > 0 && (
              <div className="relative">
                <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  type="search"
                  placeholder={t('starterExt.searchSubniche', 'Buscar subnicho...')}
                  value={subnicheSearch}
                  onChange={(e) => setSubnicheSearch(e.target.value)}
                  className="pl-9"
                  aria-label={t('starterExt.searchSubnicheAria', 'Buscar subnicho')}
                />
              </div>
            )}
            {subnichesForSelectedNiche.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t('starterWizard.noSubnicheHint', 'Nenhum subnicho disponível para este nicho no banco. Você pode continuar no próximo passo.')}</p>
            ) : subniches.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Nenhum subnicho encontrado para &quot;{subnicheSearch}&quot;. Tente outro termo.
              </p>
            ) : (
              <div className="grid gap-4 max-h-[60vh] overflow-y-auto pr-1">
                {subniches.map((sub) => (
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
                        <h5 className="font-medium">{translateNicheName(sub.name)}</h5>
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
                ))}
              </div>
            )}
          </div>
        )
      }

      case 6:
        const defaultFormats = [
          { titleKey: 'starterExt.formatTutorial', descKey: 'starterExt.formatTutorialDesc', icon: '⚡' },
          { titleKey: 'starterExt.formatAnalysis', descKey: 'starterExt.formatAnalysisDesc', icon: '📚' },
          { titleKey: 'starterExt.formatList', descKey: 'starterExt.formatListDesc', icon: '🎯' },
        ]
        const formatList = formats.length > 0
          ? formats.map((f, idx) => (
              <div key={f.id ?? idx} className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
                <div className="flex items-start gap-3">
                  <div className="text-2xl">🎬</div>
                  <div>
                    <h4 className="font-medium text-foreground">{f.name}</h4>
                    <p className="text-sm text-foreground-subtle">
                      {f.recommended_duration_seconds ? `${Math.round(f.recommended_duration_seconds / 60)} min` : t('starterExt.recommendedFormat', 'Formato recomendado')}
                    </p>
                  </div>
                </div>
              </div>
            ))
          : defaultFormats.map((format, idx) => (
              <div key={idx} className="rounded-xl border border-border bg-surface-raised p-4 transition-all duration-300 hover:shadow-md hover:border-brand/20">
                <div className="flex items-start gap-3">
                  <div className="text-2xl">{format.icon}</div>
                  <div>
                    <h4 className="font-medium text-foreground">{t(format.titleKey, '')}</h4>
                    <p className="text-sm text-foreground-subtle">{t(format.descKey, '')}</p>
                  </div>
                </div>
              </div>
            ))
        return (
          <div className="space-y-6">
            <p className="text-sm text-foreground-subtle">
              {t('starterExt.nicheChosenMessage', 'Seu nicho já foi escolhido. Confira os formatos recomendados e, ao clicar no botão abaixo, seu plano de 21 dias (10 dias com 3 vídeos por dia) será gerado e você será levado ao Meu Lançamento.')}
            </p>
            {(exampleChannelsWithName.length > 0 || exampleChannels.length > 0 || rpmBenchmark != null) && (
              <div className="rounded-xl border border-border bg-surface-raised p-4">
                {rpmBenchmark != null && rpmBenchmark > 0 && (
                  <div className="text-sm text-foreground-subtle mb-2">
                    <span className="font-medium text-foreground">{t('starterExt.typicalRpm', 'RPM típico neste nicho:')}</span>{' '}
                    <Badge variant="secondary">${rpmBenchmark.toFixed(2)} / 1k views</Badge>
                    <span className="text-foreground-subtle ml-1">{t('starterExt.marketRef', '(referência do mercado)')}</span>
                  </div>
                )}
                {(exampleChannelsWithName.length > 0 || exampleChannels.length > 0) && (
                <>
                <h3 className="font-medium text-foreground mb-2">{t('starterExt.referenceChannels', 'Canais de referência neste nicho')}</h3>
                <p className="text-sm text-foreground-subtle mb-2">{t('starterExt.referenceChannelsDesc', 'Confira canais que já atuam nessa área para inspiração.')}</p>
                <ul className="flex flex-wrap gap-2">
                  {(exampleChannelsWithName.length > 0 ? exampleChannelsWithName : exampleChannels.map((url) => ({ url, name: undefined }))).map((item: { url: string; name?: string }, i) => {
                    const url = item.url
                    const name = item.name || t('starterExt.channelLabel', 'Canal {{n}}').replace('{{n}}', String(i + 1))
                    return (
                      <li key={i}>
                        <a
                          href={url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 rounded-md bg-muted px-2 py-1 text-sm text-foreground hover:bg-brand/10 hover:text-brand"
                        >
                          <ExternalLink className="size-3.5" />
                          {name}
                        </a>
                      </li>
                    )
                  })}
                </ul>
                </>
                )}
              </div>
            )}

            <h3 className="font-medium">{t('starterExt.recommendedFormats', 'Formatos de Vídeo Recomendados')}</h3>
            <div className="grid gap-4">{formatList}</div>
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
      className="flex min-w-0 w-full max-w-4xl flex-col gap-6 md:mx-auto xl:max-w-6xl"
    >
      {/* Progress */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-sm text-foreground-subtle">
          <span>{t('starterWizard.stepXofY', 'Passo {{current}} de {{total}}').replace('{{current}}', String(currentStep)).replace('{{total}}', String(wizardSteps.length))}</span>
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
        className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 w-full min-w-0"
        data-slot="starter-wizard-step"
      >
        <div className="flex items-center gap-2">
          <CurrentIcon className="size-5 text-brand" />
          <h3 className="font-semibold text-foreground">{currentStepData ? t(`starterWizard.step${currentStep}Title`, '') : ''}</h3>
        </div>
        <p className="mt-1 text-sm text-foreground-subtle">{currentStepData ? t(`starterWizard.step${currentStep}Description`, '') : ''}</p>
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
        {!canProceed() && !isGenerating && currentStep < 6 && (
          <p className="text-center text-sm text-foreground-subtle">
            Conclua este passo para avançar.
          </p>
        )}
        <div className="flex items-center justify-between">
          <Button
            variant="outline"
            onClick={currentStep === 1
              ? () => router.push(launchId ? `/dashboard/my-launch?launch_id=${launchId}` : '/dashboard/my-launches')
              : prevStep}
            disabled={isGenerating}
          >
            <ChevronLeft className="h-4 w-4 mr-2" />
            {t('starterWizard.back', 'Voltar')}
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
              <Rocket className="h-4 w-4 mr-2" />
              Ir para Meu Lançamento
            </>
          ) : (
            <>
              {t('starterWizard.next', 'Próximo')}
              <ChevronRight className="h-4 w-4 ml-2" />
            </>
          )}
        </Button>
        </div>
      </div>
    </div>
  )
}
