'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { 
  Lightbulb, 
  Loader2, 
  CheckCircle, 
  XCircle,
  Clock,
  TrendingUp
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { t } from '@/lib/i18n/translate'
import {
  generateVideoIdeas,
  getNiches,
  getSubnichesByNicheId,
  type IdeaGenerationRequest,
  type IdeaGenerationResponse,
  type NicheWithScore,
  type SubnicheWithScore
} from '@/lib/api/starter'
import { useScriptLocaleOptions } from '@/lib/hooks/use-script-locale-options'

interface LLMConfig {
  id: string
  provider: string
  display_name: string
  model: string
  available_models: string[]
}

interface IdeaGeneratorProps {
  configs: LLMConfig[]
  niche?: string
  subniche?: string
  /** Resultado da última geração (persistido ao trocar de aba). */
  initialResult?: IdeaGenerationResponse | null
  onIdeasGenerated?: (ideas: IdeaGenerationResponse) => void
}

export function IdeaGenerator({ configs, niche, subniche, initialResult, onIdeasGenerated }: IdeaGeneratorProps) {
  const scriptLocaleOptions = useScriptLocaleOptions()
  const [selectedConfig, setSelectedConfig] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [ideaRequest, setIdeaRequest] = useState<Partial<IdeaGenerationRequest>>({
    niche: niche || '',
    subniche: subniche || '',
    content_type: 'video',
    count: 5,
    language: 'pt-BR'
  })
  const [ideasResult, setIdeasResult] = useState<IdeaGenerationResponse | null>(null)

  const displayResult = ideasResult ?? initialResult ?? null

  const [nichesList, setNichesList] = useState<NicheWithScore[]>([])
  const [subnichesList, setSubnichesList] = useState<SubnicheWithScore[]>([])
  const [selectedNicheId, setSelectedNicheId] = useState<string>('')
  const [selectedSubnicheId, setSelectedSubnicheId] = useState<string>('')
  const [loadingNiches, setLoadingNiches] = useState(true)

  useEffect(() => {
    if (configs.length > 0) {
      setSelectedConfig(configs[0].id)
    }
  }, [configs])

  useEffect(() => {
    getNiches({ limit: 100 })
      .then((res) => {
        setNichesList(res.niches)
        if (res.niches.length > 0 && !selectedNicheId && niche) {
          const match = res.niches.find((n) => n.name === niche)
          if (match) setSelectedNicheId(String(match.id))
        } else if (res.niches.length > 0 && !selectedNicheId) {
          setSelectedNicheId(String(res.niches[0].id))
          setIdeaRequest((prev) => ({ ...prev, niche: res.niches[0].name }))
        }
      })
      .catch(() => setNichesList([]))
      .finally(() => setLoadingNiches(false))
  }, [])

  useEffect(() => {
    if (!selectedNicheId) {
      setSubnichesList([])
      setSelectedSubnicheId('')
      setIdeaRequest((prev) => ({ ...prev, subniche: '' }))
      return
    }
    getSubnichesByNicheId(Number(selectedNicheId), { limit: 100 })
      .then((res) => {
        setSubnichesList(res.subniches)
        if (res.subniches.length > 0 && subniche) {
          const match = res.subniches.find((s) => s.name === subniche)
          if (match) {
            setSelectedSubnicheId(String(match.id))
            setIdeaRequest((prev) => ({ ...prev, subniche: match.name }))
          } else {
            setSelectedSubnicheId(String(res.subniches[0].id))
            setIdeaRequest((prev) => ({ ...prev, subniche: res.subniches[0].name }))
          }
        } else if (res.subniches.length > 0) {
          setSelectedSubnicheId(String(res.subniches[0].id))
          setIdeaRequest((prev) => ({ ...prev, subniche: res.subniches[0].name }))
        } else {
          setSelectedSubnicheId('')
          setIdeaRequest((prev) => ({ ...prev, subniche: '' }))
        }
      })
      .catch(() => {
        setSubnichesList([])
        setSelectedSubnicheId('')
        setIdeaRequest((prev) => ({ ...prev, subniche: '' }))
      })
  }, [selectedNicheId])

  const getSelectedConfig = () => configs.find(c => c.id === selectedConfig)

  const handleGenerateIdeas = async () => {
    if (!ideaRequest.niche || !ideaRequest.subniche || !ideaRequest.content_type) {
      setMessage({ type: 'error', text: t('llmGen.fillNicheSubnicheType', 'Preencha niche, subniche e tipo de conteúdo') })
      return
    }

    setLoading(true)
    setMessage(null)

    try {
      const config = getSelectedConfig()
      const request: IdeaGenerationRequest = {
        niche: ideaRequest.niche!,
        subniche: ideaRequest.subniche!,
        content_type: ideaRequest.content_type!,
        target_audience: ideaRequest.target_audience,
        count: ideaRequest.count || 5,
        provider: config?.provider,
        model: config?.model
      }

      const result = await generateVideoIdeas(request)
      setIdeasResult(result)
      setMessage({ type: 'success', text: t('llmGen.ideasGeneratedSuccess', 'Ideias geradas com sucesso!') })
      onIdeasGenerated?.(result)
    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setLoading(false)
    }
  }

  if (configs.length === 0) {
    return (
      <Card>
        <CardContent className="flex flex-col items-center justify-center py-8">
          <Lightbulb className="h-8 w-8 text-muted-foreground mb-3" />
          <h3 className="text-sm font-medium mb-2">{t('pages.llm.noConfigTitle', 'Nenhuma configuração LLM')}</h3>
          <p className="text-xs text-muted-foreground text-center">
            Configure um provedor LLM para gerar ideias
          </p>
        </CardContent>
      </Card>
    )
  }

  const count = Math.min(Math.max(Number(ideaRequest.count) || 1, 1), 10)
  const summaryNiche = ideaRequest.niche && ideaRequest.subniche
    ? `${ideaRequest.subniche} (nicho ${ideaRequest.niche})`
    : ''

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Lightbulb className="h-4 w-4" />
          Gerar Ideias Virais
        </CardTitle>
        <CardDescription className="text-xs">
          Escolha o nicho e o subnicho, defina quantas ideias quer e clique em Gerar. A IA gera título, descrição e potencial viral para cada uma — você pode usar as melhores no Meu Lançamento.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="idea-niche" className="text-xs font-medium">Niche</Label>
            <Select
              value={selectedNicheId}
              onValueChange={(id) => {
                setSelectedNicheId(id)
                const n = nichesList.find((x) => String(x.id) === id)
                setIdeaRequest((prev) => ({ ...prev, niche: n?.name ?? '' }))
              }}
              disabled={loadingNiches}
            >
              <SelectTrigger id="idea-niche" className="h-8 text-xs">
                <SelectValue placeholder={loadingNiches ? t('common.loading', 'Carregando...') : t('llmGen.selectNiche', 'Selecione o nicho')} />
              </SelectTrigger>
              <SelectContent>
                {nichesList.map((n) => (
                  <SelectItem key={n.id} value={String(n.id)} className="text-xs">
                    {n.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label htmlFor="idea-subniche" className="text-xs font-medium">Subniche</Label>
            <Select
              value={selectedSubnicheId}
              onValueChange={(id) => {
                setSelectedSubnicheId(id)
                const s = subnichesList.find((x) => String(x.id) === id)
                setIdeaRequest((prev) => ({ ...prev, subniche: s?.name ?? '' }))
              }}
              disabled={!selectedNicheId || subnichesList.length === 0}
            >
              <SelectTrigger id="idea-subniche" className="h-8 text-xs">
                <SelectValue placeholder={!selectedNicheId ? t('llmGen.selectNicheFirst', 'Selecione o nicho antes') : t('llmGen.selectSubniche', 'Selecione o subnicho')} />
              </SelectTrigger>
              <SelectContent>
                {subnichesList.map((s) => (
                  <SelectItem key={s.id} value={String(s.id)} className="text-xs">
                    {s.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="idea-content-type" className="text-xs font-medium">{t('llmGen.contentTypeLabel', 'Tipo de Conteúdo')}</Label>
            <Select value={ideaRequest.content_type} onValueChange={(value) => setIdeaRequest(prev => ({ ...prev, content_type: value }))}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue placeholder={t('llmGen.type', 'Tipo')} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="video">{t('llmGen.videoOption', 'Vídeo')}</SelectItem>
                <SelectItem value="series">{t('llmGen.seriesOption', 'Série')}</SelectItem>
                <SelectItem value="shorts">Shorts</SelectItem>
                <SelectItem value="tutorial">{t('llmGen.styleTutorial', 'Tutorial')}</SelectItem>
                <SelectItem value="review">{t('llmGen.styleReview', 'Review')}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label htmlFor="idea-count" className="text-xs font-medium">Quantidade de ideias</Label>
            <Input
              id="idea-count"
              type="number"
              min={1}
              max={10}
              value={ideaRequest.count ?? ''}
              onChange={(e) => setIdeaRequest(prev => ({ ...prev, count: parseInt(e.target.value, 10) || 1 }))}
              placeholder="5"
              className="h-8 text-xs"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="idea-language" className="text-xs font-medium">Idioma</Label>
            <Select value={ideaRequest.language || 'pt-BR'} onValueChange={(value) => setIdeaRequest(prev => ({ ...prev, language: value }))}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue placeholder={t('llmGen.language', 'Idioma')} />
              </SelectTrigger>
              <SelectContent>
                {scriptLocaleOptions.map((o) => (
                  <SelectItem key={o.value} value={o.value} className="text-xs">
                    {o.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label htmlFor="llm-config" className="text-xs font-medium">{t('llmGen.llmProviderLabel', 'Provedor LLM')}</Label>
            <Select value={selectedConfig} onValueChange={setSelectedConfig}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue placeholder={t('llmGen.select', 'Selecione')} />
              </SelectTrigger>
              <SelectContent>
                {configs.map((config) => (
                  <SelectItem key={config.id} value={config.id} className="text-xs">
                    {config.display_name} - {config.model}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        {summaryNiche && (
          <p className="text-xs text-muted-foreground bg-muted/50 rounded-md px-3 py-2">
            {t('llmGen.ideasCountMessage', 'Serão geradas {{count}} ideia(s) de vídeo para {{niche}}.').replace('{{count}}', String(count)).replace('{{niche}}', summaryNiche)}
          </p>
        )}

        <Button onClick={handleGenerateIdeas} disabled={loading} className="w-full h-8 text-xs">
          {loading ? (
            <>
              <Loader2 className="mr-1 h-3 w-3 animate-spin" />
              Gerando ideias...
            </>
          ) : (
            <>
              <Lightbulb className="mr-1 h-3 w-3" />
              Gerar {count} ideia{count !== 1 ? 's' : ''}
            </>
          )}
        </Button>

        {message && (
          <Alert variant={message.type === 'success' ? 'default' : 'destructive'} className="py-2">
            <div className="flex items-center gap-2">
              {message.type === 'success' ? (
                <CheckCircle className="h-3 w-3 text-green-600" />
              ) : (
                <XCircle className="h-3 w-3" />
              )}
              <AlertDescription className="text-xs">{message.text}</AlertDescription>
            </div>
          </Alert>
        )}

        {displayResult && (
          <div className="space-y-3 border-t border-border pt-4">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <h4 className="text-sm font-medium text-foreground">
                Ideias geradas ({displayResult.ideas?.length ?? 0})
              </h4>
              <div className="flex items-center gap-3 text-xs text-muted-foreground">
                <span>Resultado mantido ao trocar de aba.</span>
                {displayResult.metadata?.tokens_used != null && (
                  <span className="flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {Number(displayResult.metadata.tokens_used).toLocaleString()} tokens
                  </span>
                )}
              </div>
            </div>
            {!displayResult.ideas?.length ? (
              <p className="text-xs text-muted-foreground py-2">
                {t('llmGen.noIdeasReturned', 'Nenhuma ideia retornada. Tente gerar novamente ou altere nicho/subnicho.')}
              </p>
            ) : (
              <div className="space-y-3 max-h-96 overflow-y-auto">
                {displayResult.ideas.map((idea, index) => {
                  const d = idea.difficulty?.toLowerCase?.() || 'medium'
                  const diffLabel = d === 'easy' ? t('llmGen.difficultyEasy', 'Fácil') : d === 'hard' ? t('llmGen.difficultyHard', 'Difícil') : t('llmGen.difficultyMedium', 'Médio')
                  return (
                    <Card key={index} className="bg-surface">
                      <CardContent className="pt-3 pb-3">
                        <div className="flex items-start justify-between gap-2 mb-1">
                          <h4 className="text-sm font-semibold text-foreground leading-tight">
                            {idea.title || `Ideia ${index + 1}`}
                          </h4>
                          <div className="flex items-center gap-2 shrink-0">
                            <Badge variant={d === 'easy' ? 'default' : d === 'hard' ? 'destructive' : 'secondary'} className="text-xs px-1.5 py-0">
                              {diffLabel}
                            </Badge>
                            {idea.viral_potential != null && (
                              <span className="flex items-center gap-0.5 text-xs text-muted-foreground">
                                <TrendingUp className="h-3 w-3" />
                                {idea.viral_potential}%
                              </span>
                            )}
                          </div>
                        </div>
                        {idea.description && (
                          <p className="text-xs text-muted-foreground mb-2">{idea.description}</p>
                        )}
                        {idea.estimated_views && (
                          <p className="text-xs text-muted-foreground">👁️ {idea.estimated_views}</p>
                        )}
                      </CardContent>
                    </Card>
                  )
                })}
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
