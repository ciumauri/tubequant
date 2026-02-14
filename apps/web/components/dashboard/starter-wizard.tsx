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
  Search,
  ArrowUpRight,
  TrendingDown,
} from 'lucide-react'
import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Progress } from '@/components/ui/progress'
import { Badge } from '@/components/ui/badge'
import {
  generateContentPlan,
  getVideoFormatsBySubnicheId,
  getNiches,
  type RecommendationRequest,
  type RecommendationResponse,
  type ContentPlanGenerationResponse,
  type VideoFormat,
  type NicheWithScore,
} from '@/lib/api/starter'
import { getScrapedNiches, type ScrapedNicheItem } from '@/lib/api/dashboard'
import { VideosEmAlta } from '@/components/dashboard/videos-em-alta'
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
    title: 'Formatos de Vídeo',
    description: 'Templates e exemplos para começar',
    icon: Play,
  },
  {
    id: 7,
    title: 'Plano de Conteúdo',
    description: 'Seu plano personalizado de 7 dias',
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

const saturationLabels: Record<string, { label: string; className: string }> = {
  low: { label: 'Baixa', className: 'text-success bg-success/10' },
  medium: { label: 'Média', className: 'text-warning bg-warning/10' },
  high: { label: 'Alta', className: 'text-destructive bg-destructive/10' },
}

export function StarterWizard() {
  const router = useRouter()
  const [currentStep, setCurrentStep] = useState(1)
  const [isGenerating, setIsGenerating] = useState(false)
  const [recommendations, setRecommendations] = useState<RecommendationResponse | null>(null)
  const [selectedNiche, setSelectedNiche] = useState<string | null>(null)
  const [selectedNicheId, setSelectedNicheId] = useState<number | null>(null)
  const [selectedSubniche, setSelectedSubniche] = useState<number | null>(null)
  const [contentPlan, setContentPlan] = useState<ContentPlanGenerationResponse | null>(null)
  const [formats, setFormats] = useState<VideoFormat[]>([])
  const [nichesExplore, setNichesExplore] = useState<ScrapedNicheItem[]>([])
  const [starterNiches, setStarterNiches] = useState<NicheWithScore[]>([])
  const [loadingNiches, setLoadingNiches] = useState(true)
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<'video_count'>('video_count')

  useEffect(() => {
    if (currentStep === 6 && selectedSubniche !== null) {
      getVideoFormatsBySubnicheId(selectedSubniche)
        .then((r) => setFormats(r.formats ?? []))
        .catch(() => setFormats([]))
    }
  }, [currentStep, selectedSubniche])

  // Carregar nichos do sistema
  useEffect(() => {
    const loadNiches = async () => {
      try {
        setLoadingNiches(true)
        
        // Carrega nichos do scraper
        const scrapedData = await getScrapedNiches()
        setNichesExplore(scrapedData)
        
        // Carrega nichos do starter para mapear IDs
        const starterData = await getNiches()
        setStarterNiches(starterData.niches)
        
        console.log('DEBUG: Nichos scraper:', scrapedData)
        console.log('DEBUG: Niches starter:', starterData.niches)
      } catch (error) {
        console.error('Erro ao carregar nichos:', error)
        toast.error('Erro ao carregar nichos do sistema', {
          description: 'Usando dados de recomendação alternativos'
        })
      } finally {
        setLoadingNiches(false)
      }
    }
    
    loadNiches()
  }, [])

  // Form data — sem valor inicial para obrigar conclusão de cada passo
  const [goal, setGoal] = useState<string>('')
  const [timeAvailable, setTimeAvailable] = useState<string>('')
  const [country, setCountry] = useState<string>('')
  const [language, setLanguage] = useState<string>('')
  const [experienceLevel, setExperienceLevel] = useState<string>('')

  const canProceed = () => {
    switch (currentStep) {
      case 1:
        return goal !== ''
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
    if (currentStep === 3) {
      // Não precisa mais gerar recomendações, já temos os nichos do sistema
      setCurrentStep(4)
      return
    }
    if (currentStep === 6 && selectedNicheId !== null) {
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
    if (selectedNicheId === null) return
    setIsGenerating(true)
    try {
      const timeMap = { low: 5, medium: 15, high: 30 }
      const effortMap = { low: '15min' as const, medium: '30min' as const, high: '1h' as const }
      const res = await generateContentPlan({
        niche_id: selectedNicheId,
        subniche_id: selectedSubniche && selectedSubniche !== 0 ? selectedSubniche : undefined,
        period_days: 7,
        goal: goal === 'income' ? 'income' : goal === 'engagement' ? 'personal' : 'business',
        time_available_hours: timeMap[timeAvailable as keyof typeof timeMap] ?? 15,
        format: 'shorts',
        effort: effortMap[timeAvailable as keyof typeof effortMap] ?? '30min',
      })
      setContentPlan(res)
      setCurrentStep(7)
      toast.success('Plano gerado!', { description: 'Seu plano de 7 dias foi criado.' })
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

  // Mapear nome do nicho (scraper) para ID do starter; category = agrupamento do nicho no starter
  const getNicheIdByName = (nicheName: string): number | null => {
    const niche = starterNiches.find(n => 
      n.name.toLowerCase() === nicheName.toLowerCase() ||
      n.category?.toLowerCase() === nicheName.toLowerCase()
    )
    return niche ? niche.id : null
  }

  // Filtrar e ordenar nichos
  const getFilteredNiches = () => {
    const filtered = nichesExplore.filter(
      (n) =>
        n.source.toLowerCase().includes(searchQuery.toLowerCase())
    )
    
    return filtered.sort((a, b) => {
      if (sortBy === 'video_count') return b.video_count - a.video_count
      return b.video_count - a.video_count  // Default: ordenar por número de vídeos
    })
  }

  
  const renderStepContent = () => {
    switch (currentStep) {
      case 1:
        return (
          <div className="space-y-6">
            <RadioGroup value={goal} onValueChange={setGoal} className="space-y-4">
              {goals.map((g) => (
                <div key={g.value} className="flex items-start space-x-3">
                  <RadioGroupItem value={g.value} id={g.value} />
                  <div className="flex-1">
                    <Label htmlFor={g.value} className="flex items-center gap-2 font-medium">
                      <g.icon className="h-4 w-4" />
                      {g.label}
                    </Label>
                    <p className="text-sm text-muted-foreground mt-1">{g.description}</p>
                  </div>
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
                <div key={option.value} className="flex items-start space-x-3">
                  <RadioGroupItem value={option.value} id={option.value} />
                  <div className="flex-1">
                    <Label htmlFor={option.value} className="font-medium">
                      {option.label}
                    </Label>
                    <p className="text-sm text-muted-foreground mt-1">{option.description}</p>
                  </div>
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
        const filteredNiches = getFilteredNiches()
        const hasNiches = nichesExplore.length > 0
        return (
          <div className="space-y-6">
            {hasNiches ? (
              <>
                <div className="bg-linear-to-r from-blue-50 to-purple-50 dark:from-blue-900/20 dark:to-purple-900/20 p-6 rounded-lg">
                  <h3 className="font-semibold text-lg mb-2">
                    {nichesExplore.length} nichos encontrados no sistema!
                  </h3>
                  <p className="text-muted-foreground">
                    Nichos reais extraídos dos vídeos do YouTube
                  </p>
                </div>

                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="relative max-w-sm flex-1">
                    <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-foreground-subtle" />
                    <input
                      type="text"
                      placeholder="Buscar nichos..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      className="w-full rounded-lg border border-border bg-surface-raised py-2.5 pl-10 pr-4 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                    />
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-foreground-subtle">Ordenar:</span>
                    {(['video_count'] as const).map((option) => (
                      <button
                        key={option}
                        type="button"
                        onClick={() => setSortBy(option)}
                        className={cn(
                          'rounded-lg px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                          sortBy === option
                            ? 'bg-primary text-primary-foreground'
                            : 'bg-surface-raised text-foreground-subtle hover:text-foreground'
                        )}
                      >
                        {option === 'video_count' ? 'Vídeos' : 'Vídeos'}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid gap-4">
                  <h4 className="font-medium">Escolha um Nicho</h4>
                  {filteredNiches.map((niche) => (
                    <Card 
                      key={niche.source} 
                      className={`p-4 cursor-pointer transition-all ${
                        selectedNiche === niche.source ? 'ring-2 ring-brand bg-brand/5' : 'hover:bg-muted'
                      }`}
                      onClick={() => {
                        const nicheId = getNicheIdByName(niche.source)
                        setSelectedNiche(niche.source)
                        setSelectedNicheId(nicheId)
                      }}
                    >
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-2">
                            <h5 className="font-medium">{niche.source}</h5>
                          </div>
                          <div className="flex items-center gap-2 text-sm text-muted-foreground mb-2">
                            <span>{niche.video_count} vídeos encontrados</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <Badge variant="secondary">
                              {niche.video_count.toLocaleString('pt-BR')} vídeos
                            </Badge>
                            <Badge variant="outline">
                              Nicho do scraper
                            </Badge>
                          </div>
                        </div>
                        {selectedNiche === niche.source && (
                          <Check className="h-5 w-5 text-brand" />
                        )}
                      </div>
                    </Card>
                  ))}
                </div>

                {filteredNiches.length === 0 && searchQuery && (
                  <div className="flex flex-col items-center gap-3 rounded-xl border border-border bg-surface-raised py-12">
                    <Search className="size-8 text-foreground-subtle" />
                    <p className="text-sm text-foreground-subtle text-center">
                      Nenhum nicho encontrado com essa busca.
                    </p>
                  </div>
                )}
              </>
            ) : loadingNiches ? (
              <div className="flex flex-col items-center justify-center py-12 space-y-4">
                <Loader2 className="h-8 w-8 animate-spin text-brand" />
                <p className="text-muted-foreground">Carregando nichos do sistema...</p>
              </div>
            ) : (
              <div className="rounded-lg border border-border bg-muted/30 p-6 text-center space-y-4">
                <p className="font-medium text-foreground">
                  Nenhum nicho disponível no momento
                </p>
                <p className="text-sm text-muted-foreground max-w-md mx-auto">
                  Os nichos ainda não foram configurados no sistema. Você pode ir em <strong>Planos de Conteúdo</strong> e criar um plano rápido se já tiver um plano anterior, ou tente novamente mais tarde.
                </p>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => router.push('/dashboard/content-plans')}
                >
                  Ir para Planos de Conteúdo
                </Button>
              </div>
            )}
          </div>
        )

      case 5:
        // Tentar usar subnichos da API starter, mas se não houver, mostrar mensagem
        const subnichesForNiche = recommendations?.subniches.filter(s => s.niche_id === parseInt(selectedNiche || '0')) ?? []
        const subnichesToShow = subnichesForNiche.length > 0 ? subnichesForNiche.slice(0, 5) : []
        
        // Se não há subnichos na API starter, mostrar opção de continuar sem subnicho
        if (subnichesToShow.length === 0) {
          return (
            <div className="space-y-6">
              <div className="bg-linear-to-r from-blue-50 to-purple-50 dark:from-blue-900/20 dark:to-purple-900/20 p-6 rounded-lg">
                <h3 className="font-semibold text-lg mb-2">
                  Subnichos não disponíveis
                </h3>
                <p className="text-muted-foreground">
                  Este nicho não possui subnichos cadastrados no sistema. Você pode continuar com o nicho principal.
                </p>
              </div>
              
              <Card 
                className={`p-4 cursor-pointer transition-all ${
                  selectedSubniche === 0 ? 'ring-2 ring-brand bg-brand/5' : 'hover:bg-muted'
                }`}
                onClick={() => setSelectedSubniche(0)}
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <h5 className="font-medium">Continuar sem subnicho</h5>
                    <p className="text-sm text-muted-foreground mt-1">
                      Use o nicho principal "{nichesExplore.find(n => n.source === selectedNiche)?.source}" para seu plano
                    </p>
                  </div>
                  {selectedSubniche === 0 && (
                    <Check className="h-5 w-5 text-brand" />
                  )}
                </div>
              </Card>
            </div>
          )
        }
        
        return (
          <div className="space-y-6">
            <h3 className="font-medium">Escolha um Subnicho</h3>
            {subnichesToShow.map((subniche) => (
              <Card 
                key={subniche.id} 
                className={`p-4 cursor-pointer transition-all ${
                  selectedSubniche === subniche.id ? 'ring-2 ring-brand bg-brand/5' : 'hover:bg-muted'
                }`}
                onClick={() => setSelectedSubniche(subniche.id)}
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <h5 className="font-medium">{subniche.name}</h5>
                    {subniche.score && (
                      <div className="flex items-center gap-2 mt-2">
                        <Badge variant="secondary">
                          Score: {subniche.score.toFixed(1)}
                        </Badge>
                      </div>
                    )}
                  </div>
                  {selectedSubniche === subniche.id && (
                    <Check className="h-5 w-5 text-brand" />
                  )}
                </div>
              </Card>
            ))}
          </div>
        )

      case 6:
        const formatList = formats.length > 0
          ? formats.map((f, idx) => (
              <Card key={f.id ?? idx} className="p-4">
                <div className="flex items-start gap-3">
                  <div className="text-2xl">🎬</div>
                  <div>
                    <h4 className="font-medium">{f.name}</h4>
                    <p className="text-sm text-muted-foreground">
                      {f.recommended_duration_seconds ? `${Math.round(f.recommended_duration_seconds / 60)} min` : 'Formato recomendado'}
                    </p>
                  </div>
                </div>
              </Card>
            ))
          : [
              { title: 'Tutorial Rápido', desc: '5-10 minutos, direto ao ponto', icon: '⚡' },
              { title: 'Análise Profunda', desc: '15-20 minutos, conteúdo detalhado', icon: '📚' },
              { title: 'Entrevista', desc: '20-30 minutos, conversa com especialistas', icon: '🎤' },
            ].map((format, idx) => (
              <Card key={idx} className="p-4">
                <div className="flex items-start gap-3">
                  <div className="text-2xl">{format.icon}</div>
                  <div>
                    <h4 className="font-medium">{format.title}</h4>
                    <p className="text-sm text-muted-foreground">{format.desc}</p>
                  </div>
                </div>
              </Card>
            ))
        return (
          <div className="space-y-6">
            <h3 className="font-medium">Formatos de Vídeo Recomendados</h3>
            <div className="grid gap-4">{formatList}</div>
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
            <h3 className="font-medium">Seu Plano de Conteúdo</h3>
            <Card className="p-6">
              <div className="space-y-4">
                <div className="text-center">
                  <div className="text-4xl mb-2">🎯</div>
                  <h4 className="text-xl font-semibold">Plano de 7 Dias Criado!</h4>
                  <p className="text-muted-foreground">
                    {planData?.niche ? `Baseado em: ${planData.niche}` : nichesExplore.find(n => n.source === selectedNiche)?.source}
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
            </Card>
          </div>
        )

      default:
        return null
    }
  }

  const currentStepData = wizardSteps.find(step => step.id === currentStep)
  const CurrentIcon = currentStepData?.icon || Target

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      {/* Header */}
      <div className="text-center space-y-4">
        <div className="flex items-center justify-center gap-2">
          <Zap className="h-8 w-8 text-brand" />
          <h1 className="text-3xl font-bold">Starter AI</h1>
        </div>
        <p className="text-muted-foreground">
          Deixe nossa IA encontrar o nicho perfeito para você começar no YouTube
        </p>
      </div>

      {/* Progress */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-sm">
          <span>Passo {currentStep} de {wizardSteps.length}</span>
          <span>{Math.round((currentStep / wizardSteps.length) * 100)}%</span>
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
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <CurrentIcon className="h-5 w-5" />
            {currentStepData?.title}
          </CardTitle>
          <CardDescription>{currentStepData?.description}</CardDescription>
        </CardHeader>
        <CardContent className="pt-6">
          {isGenerating ? (
            <div className="flex flex-col items-center justify-center py-12 space-y-4">
              <Loader2 className="h-8 w-8 animate-spin text-brand" />
              <p className="text-muted-foreground">Analisando seu perfil...</p>
              <p className="text-sm text-muted-foreground">
                Isso pode levar até 30 segundos
              </p>
            </div>
          ) : (
            renderStepContent()
          )}
        </CardContent>
      </Card>

      {/* Navigation Buttons */}
      <div className="flex flex-col gap-2">
        {!canProceed() && !isGenerating && currentStep < 7 && (
          <p className="text-center text-sm text-muted-foreground">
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
              <Target className="h-4 w-4 mr-2" />
              Ver Nichos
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
              Ver Formatos
            </>
          ) : currentStep === 7 ? (
            <>
              <TrendingUp className="h-4 w-4 mr-2" />
              Concluir Plano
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
