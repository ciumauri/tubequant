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
} from 'lucide-react'
import { useState, useEffect } from 'react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Progress } from '@/components/ui/progress'
import { Badge } from '@/components/ui/badge'
import { getRecommendations, type RecommendationRequest, type RecommendationResponse } from '@/lib/api/starter'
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

export function StarterWizard() {
  const [currentStep, setCurrentStep] = useState(1)
  const [isGenerating, setIsGenerating] = useState(false)
  const [recommendations, setRecommendations] = useState<RecommendationResponse | null>(null)
  
  // Form data
  const [goal, setGoal] = useState<string>('growth')
  const [timeAvailable, setTimeAvailable] = useState<string>('medium')
  const [country, setCountry] = useState<string>('BR')
  const [language, setLanguage] = useState<string>('pt-BR')
  const [experienceLevel, setExperienceLevel] = useState<string>('beginner')

  const canProceed = () => {
    switch (currentStep) {
      case 1:
        return goal !== ''
      case 2:
        return timeAvailable !== ''
      case 3:
        return country !== '' && language !== ''
      case 4:
        return recommendations !== null
      default:
        return false
    }
  }

  const nextStep = async () => {
    if (currentStep === 3 && !recommendations) {
      await generateRecommendations()
    } else if (currentStep < 4) {
      setCurrentStep(currentStep + 1)
    }
  }

  const prevStep = () => {
    if (currentStep > 1) {
      setCurrentStep(currentStep - 1)
    }
  }

  const generateRecommendations = async () => {
    setIsGenerating(true)
    try {
      const request: RecommendationRequest = {
        goal: goal as any,
        time_available: timeAvailable as any,
        country,
        language,
        experience_level: experienceLevel as any,
      }
      
      const response = await getRecommendations(request)
      setRecommendations(response)
      setCurrentStep(4)
      
      toast.success('Recomendações geradas!', {
        description: `Encontramos ${response.niches.length} nichos perfeitos para você.`,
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
                <Select value={country} onValueChange={setCountry}>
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
                <Select value={language} onValueChange={setLanguage}>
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
              <Select value={experienceLevel} onValueChange={setExperienceLevel}>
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
                    {recommendations.total_results} nichos encontrados para você!
                  </h3>
                  <p className="text-muted-foreground">
                    Baseado nos seus filtros: {Object.values(recommendations.filters_applied).filter(Boolean).join(', ')}
                  </p>
                </div>

                <div className="grid gap-4">
                  <h4 className="font-medium">Nichos Recomendados</h4>
                  {recommendations.niches.slice(0, 3).map((niche) => (
                    <Card key={niche.id} className="p-4">
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <h5 className="font-medium">{niche.name}</h5>
                          {niche.score && (
                            <div className="flex items-center gap-2 mt-2">
                              <Badge variant="secondary">
                                Score: {niche.score.toFixed(1)}
                              </Badge>
                              <Badge variant="outline">
                                Crescimento: {niche.growth_score?.toFixed(1) || 'N/A'}
                              </Badge>
                            </div>
                          )}
                        </div>
                        <TrendingUp className="h-5 w-5 text-green-500" />
                      </div>
                    </Card>
                  ))}
                </div>

                {recommendations.subniches.length > 0 && (
                  <div className="grid gap-4">
                    <h4 className="font-medium">Subnichos Recomendados</h4>
                    {recommendations.subniches.slice(0, 3).map((subniche) => (
                      <Card key={subniche.id} className="p-4">
                        <div className="flex items-start justify-between">
                          <div className="flex-1">
                            <h5 className="font-medium">{subniche.name}</h5>
                            {subniche.score && (
                              <div className="flex items-center gap-2 mt-2">
                                <Badge variant="secondary">
                                  Score: {subniche.score.toFixed(1)}
                                </Badge>
                                <Badge variant="outline">
                                  Crescimento: {subniche.growth_score?.toFixed(1) || 'N/A'}
                                </Badge>
                              </div>
                            )}
                          </div>
                          <TrendingUp className="h-5 w-5 text-green-500" />
                        </div>
                      </Card>
                    ))}
                  </div>
                )}
              </>
            )}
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
              <Play className="h-4 w-4 mr-2" />
              Começar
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
  )
}
