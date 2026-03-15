'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { 
  Play, 
  FileText, 
  Lightbulb, 
  Hash, 
  Loader2, 
  CheckCircle, 
  XCircle,
  Zap,
  Settings,
  TrendingUp,
  Clock,
  Target
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { t } from '@/lib/i18n/translate'
import { getApiBaseUrl } from '@/lib/api/config'
import { getStoredToken } from '@/lib/api/auth'
import {
  generateVideoScript,
  generateVideoTitles,
  generateVideoIdeas,
  type ScriptGenerationRequest,
  type ScriptGenerationResponse,
  type TitleGenerationRequest,
  type TitleGenerationResponse,
  type IdeaGenerationRequest,
  type IdeaGenerationResponse
} from '@/lib/api/starter'

interface LLMConfig {
  id: string
  provider: string
  display_name: string
  model: string
  available_models: string[]
}

interface ContentGeneratorProps {
  niche?: string
  subniche?: string
  onContentGenerated?: (type: 'script' | 'titles' | 'ideas', content: any) => void
}

export function LLMContentGenerator({ niche, subniche, onContentGenerated }: ContentGeneratorProps) {
  const [configs, setConfigs] = useState<LLMConfig[]>([])
  const [selectedConfig, setSelectedConfig] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  
  // States para cada tipo de geração
  const [scriptRequest, setScriptRequest] = useState<Partial<ScriptGenerationRequest>>({
    niche: niche || '',
    subniche: subniche || '',
    duration_minutes: 10,
    style: 'educational'
  })
  
  const [titleRequest, setTitleRequest] = useState<Partial<TitleGenerationRequest>>({
    topic: '',
    niche: niche || '',
    count: 5
  })
  
  const [ideaRequest, setIdeaRequest] = useState<Partial<IdeaGenerationRequest>>({
    niche: niche || '',
    subniche: subniche || '',
    content_type: 'video',
    count: 5
  })
  
  // Results
  const [scriptResult, setScriptResult] = useState<ScriptGenerationResponse | null>(null)
  const [titlesResult, setTitlesResult] = useState<TitleGenerationResponse | null>(null)
  const [ideasResult, setIdeasResult] = useState<IdeaGenerationResponse | null>(null)

  useEffect(() => {
    fetchLLMConfigs()
  }, [])

  useEffect(() => {
    if (niche) {
      setScriptRequest(prev => ({ ...prev, niche }))
      setTitleRequest(prev => ({ ...prev, niche }))
      setIdeaRequest(prev => ({ ...prev, niche }))
    }
    if (subniche) {
      setScriptRequest(prev => ({ ...prev, subniche }))
      setIdeaRequest(prev => ({ ...prev, subniche }))
    }
  }, [niche, subniche])

  const fetchLLMConfigs = async () => {
    try {
      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`
      
      const response = await fetch(`${getApiBaseUrl()}/api/starter/llm-configs`, {
        method: 'GET',
        headers
      })

      if (response.ok) {
        const data = await response.json()
        setConfigs(data.configs || [])
        if (data.configs?.length > 0) {
          setSelectedConfig(data.configs[0].id)
        }
      }
    } catch (error) {
      console.error('Error fetching LLM configs:', error)
    }
  }

  const getSelectedConfig = () => configs.find(c => c.id === selectedConfig)

  const handleGenerateScript = async () => {
    if (!scriptRequest.niche || !scriptRequest.subniche) {
      setMessage({ type: 'error', text: 'Preencha niche e subniche' })
      return
    }

    setLoading(true)
    setMessage(null)

    try {
      const config = getSelectedConfig()
      const request: ScriptGenerationRequest = {
        niche: scriptRequest.niche!,
        subniche: scriptRequest.subniche!,
        duration_minutes: scriptRequest.duration_minutes || 10,
        style: scriptRequest.style || 'educational',
        provider: config?.provider,
        model: config?.model
      }

      const result = await generateVideoScript(request)
      setScriptResult(result)
      setMessage({ type: 'success', text: t('llmGen.scriptGeneratedSuccess', 'Script gerado com sucesso!') })
      onContentGenerated?.('script', result)
    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setLoading(false)
    }
  }

  const handleGenerateTitles = async () => {
    if (!titleRequest.topic || !titleRequest.niche) {
      setMessage({ type: 'error', text: t('llmGen.fillTopicNiche', 'Preencha tópico e niche') })
      return
    }

    setLoading(true)
    setMessage(null)

    try {
      const config = getSelectedConfig()
      const request: TitleGenerationRequest = {
        topic: titleRequest.topic!,
        niche: titleRequest.niche!,
        target_audience: titleRequest.target_audience,
        keywords: titleRequest.keywords,
        count: titleRequest.count || 5,
        provider: config?.provider,
        model: config?.model
      }

      const result = await generateVideoTitles(request)
      setTitlesResult(result)
      setMessage({ type: 'success', text: t('llmGen.titlesGeneratedSuccess', 'Títulos gerados com sucesso!') })
      onContentGenerated?.('titles', result)
    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setLoading(false)
    }
  }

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
      onContentGenerated?.('ideas', result)
    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setLoading(false)
    }
  }

  if (configs.length === 0) {
    return (
      <Card>
        <CardContent className="flex flex-col items-center justify-center py-12">
          <Settings className="h-12 w-12 text-muted-foreground mb-4" />
          <h3 className="text-lg font-semibold mb-2">{t('pages.llm.noConfigTitle', 'Nenhuma configuração LLM')}</h3>
          <p className="text-muted-foreground text-center mb-4">
            Configure um provedor LLM para começar a gerar conteúdo
          </p>
          <Button onClick={() => window.location.href = '/dashboard/llm-configs'}>
            Configurar LLM
          </Button>
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Zap className="h-5 w-5" />
            Gerador de Conteúdo AI
          </CardTitle>
          <CardDescription>
            Use seus provedores LLM configurados para gerar scripts, títulos e ideias
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-4">
              <div className="col-span-1">
                <Label htmlFor="llm-config">{t('llmGen.llmProviderLabel', 'Provedor LLM')}</Label>
                <Select value={selectedConfig} onValueChange={setSelectedConfig}>
                  <SelectTrigger>
                    <SelectValue placeholder={t('llmGen.selectProvider', 'Selecione um provedor')} />
                  </SelectTrigger>
                  <SelectContent>
                    {configs.map((config) => (
                      <SelectItem key={config.id} value={config.id}>
                        {config.display_name} - {config.model}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {message && (
        <Alert variant={message.type === 'success' ? 'default' : 'destructive'}>
          <div className="flex items-center gap-2">
            {message.type === 'success' ? (
              <CheckCircle className="h-4 w-4 text-green-600" />
            ) : (
              <XCircle className="h-4 w-4" />
            )}
            <AlertDescription>{message.text}</AlertDescription>
          </div>
        </Alert>
      )}

      <Tabs defaultValue="script" className="w-full">
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="script" className="flex items-center gap-2">
            <FileText className="h-4 w-4" />
            Script
          </TabsTrigger>
          <TabsTrigger value="titles" className="flex items-center gap-2">
            <Hash className="h-4 w-4" />
            Títulos
          </TabsTrigger>
          <TabsTrigger value="ideas" className="flex items-center gap-2">
            <Lightbulb className="h-4 w-4" />
            Ideias
          </TabsTrigger>
        </TabsList>

        <TabsContent value="script" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-5 w-5" />
                Gerar Script de Vídeo
              </CardTitle>
              <CardDescription>
                Crie um script detalhado para seu vídeo baseado no nicho e estilo
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="script-niche">Niche</Label>
                  <Input
                    id="script-niche"
                    value={scriptRequest.niche || ''}
                    onChange={(e) => setScriptRequest(prev => ({ ...prev, niche: e.target.value }))}
                    placeholder="Ex: Tecnologia"
                  />
                </div>
                <div>
                  <Label htmlFor="script-subniche">Subniche</Label>
                  <Input
                    id="script-subniche"
                    value={scriptRequest.subniche || ''}
                    onChange={(e) => setScriptRequest(prev => ({ ...prev, subniche: e.target.value }))}
                    placeholder={t('llmGen.topicPlaceholder', 'Ex: Programação')}
                  />
                </div>
              </div>
              
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="script-duration">{t('llmGen.durationMinutes', 'Duração (minutos)')}</Label>
                  <Input
                    id="script-duration"
                    type="number"
                    value={scriptRequest.duration_minutes || ''}
                    onChange={(e) => setScriptRequest(prev => ({ ...prev, duration_minutes: parseInt(e.target.value) }))}
                    placeholder="10"
                  />
                </div>
                <div>
                  <Label htmlFor="script-style">Estilo</Label>
                  <Select value={scriptRequest.style} onValueChange={(value) => setScriptRequest(prev => ({ ...prev, style: value }))}>
                    <SelectTrigger>
                      <SelectValue placeholder={t('llmGen.selectStyle', 'Selecione o estilo')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="educational">{t('llmGen.styleEducational', 'Educacional')}</SelectItem>
                      <SelectItem value="entertainment">{t('llmGen.styleEntertainment', 'Entretenimento')}</SelectItem>
                      <SelectItem value="tutorial">{t('llmGen.styleTutorial', 'Tutorial')}</SelectItem>
                      <SelectItem value="review">{t('llmGen.styleReview', 'Review')}</SelectItem>
                      <SelectItem value="vlog">{t('llmGen.styleVlog', 'Vlog')}</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <Button onClick={handleGenerateScript} disabled={loading} className="w-full">
                {loading ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    {t('llmGen.generating', 'Gerando...')}
                  </>
                ) : (
                  <>
                    <Play className="mr-2 h-4 w-4" />
                    Gerar Script
                  </>
                )}
              </Button>

              {scriptResult && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-sm text-muted-foreground">
                    <Clock className="h-4 w-4" />
                    Tokens usados: {scriptResult.metadata.tokens_used.toLocaleString()}
                  </div>
                  <div className="bg-muted p-4 rounded-lg">
                    <pre className="whitespace-pre-wrap text-sm">{scriptResult.script}</pre>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="titles" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Hash className="h-5 w-5" />
                Gerar Títulos Otimizados
              </CardTitle>
              <CardDescription>
                Crie títulos atraentes otimizados para YouTube SEO
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <Label htmlFor="title-topic">{t('llmGen.topicLabel', 'Tópico')}</Label>
                <Input
                  id="title-topic"
                  value={titleRequest.topic || ''}
                  onChange={(e) => setTitleRequest(prev => ({ ...prev, topic: e.target.value }))}
                  placeholder={t('llmGen.titleExamplePlaceholder', 'Ex: Como aprender programação do zero')}
                />
              </div>
              
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="title-niche">Niche</Label>
                  <Input
                    id="title-niche"
                    value={titleRequest.niche || ''}
                    onChange={(e) => setTitleRequest(prev => ({ ...prev, niche: e.target.value }))}
                    placeholder="Ex: Tecnologia"
                  />
                </div>
                <div>
                  <Label htmlFor="title-count">Quantidade</Label>
                  <Input
                    id="title-count"
                    type="number"
                    value={titleRequest.count || ''}
                    onChange={(e) => setTitleRequest(prev => ({ ...prev, count: parseInt(e.target.value) }))}
                    placeholder="5"
                  />
                </div>
              </div>

              <Button onClick={handleGenerateTitles} disabled={loading} className="w-full">
                {loading ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    {t('llmGen.generating', 'Gerando...')}
                  </>
                ) : (
                  <>
                    <Hash className="mr-2 h-4 w-4" />
                    Gerar Títulos
                  </>
                )}
              </Button>

              {titlesResult && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-sm text-muted-foreground">
                    <Clock className="h-4 w-4" />
                    Tokens usados: {titlesResult.metadata.tokens_used.toLocaleString()}
                  </div>
                  <div className="space-y-2">
                    {titlesResult.titles.map((title, index) => (
                      <div key={index} className="bg-muted p-3 rounded-lg">
                        <p className="font-medium">{index + 1}. {title}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="ideas" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Lightbulb className="h-5 w-5" />
                Gerar Ideias Virais
              </CardTitle>
              <CardDescription>
                Descubra ideias de conteúdo com potencial viral
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="idea-niche">Niche</Label>
                  <Input
                    id="idea-niche"
                    value={ideaRequest.niche || ''}
                    onChange={(e) => setIdeaRequest(prev => ({ ...prev, niche: e.target.value }))}
                    placeholder="Ex: Tecnologia"
                  />
                </div>
                <div>
                  <Label htmlFor="idea-subniche">Subniche</Label>
                  <Input
                    id="idea-subniche"
                    value={ideaRequest.subniche || ''}
                    onChange={(e) => setIdeaRequest(prev => ({ ...prev, subniche: e.target.value }))}
                    placeholder={t('llmGen.topicPlaceholder', 'Ex: Programação')}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="idea-content-type">{t('llmGen.contentTypeLabel', 'Tipo de Conteúdo')}</Label>
                  <Select value={ideaRequest.content_type} onValueChange={(value) => setIdeaRequest(prev => ({ ...prev, content_type: value }))}>
                    <SelectTrigger>
                      <SelectValue placeholder={t('llmGen.selectType', 'Selecione o tipo')} />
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
                  <Label htmlFor="idea-count">{t('llmGen.ideasCountLabel', 'Quantidade')}</Label>
                  <Input
                    id="idea-count"
                    type="number"
                    value={ideaRequest.count || ''}
                    onChange={(e) => setIdeaRequest(prev => ({ ...prev, count: parseInt(e.target.value) }))}
                    placeholder="5"
                  />
                </div>
              </div>

              <Button onClick={handleGenerateIdeas} disabled={loading} className="w-full">
                {loading ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    {t('llmGen.generating', 'Gerando...')}
                  </>
                ) : (
                  <>
                    <Lightbulb className="mr-2 h-4 w-4" />
                    {t('llmGen.generateIdeas', 'Gerar Ideias')}
                  </>
                )}
              </Button>

              {ideasResult && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-sm text-muted-foreground">
                    <Clock className="h-4 w-4" />
                    Tokens usados: {ideasResult.metadata.tokens_used.toLocaleString()}
                  </div>
                  <div className="space-y-4">
                    {ideasResult.ideas.map((idea, index) => (
                      <Card key={index}>
                        <CardContent className="pt-4">
                          <div className="flex items-start justify-between mb-2">
                            <h4 className="font-semibold">{idea.title}</h4>
                            <div className="flex items-center gap-2">
                              <Badge variant={idea.difficulty === 'easy' ? 'default' : idea.difficulty === 'medium' ? 'secondary' : 'destructive'}>
                                {idea.difficulty}
                              </Badge>
                              <div className="flex items-center gap-1 text-sm">
                                <TrendingUp className="h-3 w-3" />
                                {idea.viral_potential}%
                              </div>
                            </div>
                          </div>
                          <p className="text-sm text-muted-foreground mb-2">{idea.description}</p>
                          <div className="flex items-center gap-4 text-xs text-muted-foreground">
                            <span>👁️ {idea.estimated_views}</span>
                          </div>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
