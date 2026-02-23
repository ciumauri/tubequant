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
import {
  generateVideoIdeas,
  getNiches,
  getSubnichesByNicheId,
  type IdeaGenerationRequest,
  type IdeaGenerationResponse,
  type NicheWithScore,
  type SubnicheWithScore
} from '@/lib/api/starter'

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
  onIdeasGenerated?: (ideas: IdeaGenerationResponse) => void
}

export function IdeaGenerator({ configs, niche, subniche, onIdeasGenerated }: IdeaGeneratorProps) {
  const [selectedConfig, setSelectedConfig] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [ideaRequest, setIdeaRequest] = useState<Partial<IdeaGenerationRequest>>({
    niche: niche || '',
    subniche: subniche || '',
    content_type: 'video',
    count: 5,
    language: 'pt-br'
  })
  const [ideasResult, setIdeasResult] = useState<IdeaGenerationResponse | null>(null)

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
      setMessage({ type: 'error', text: 'Preencha niche, subniche e tipo de conteúdo' })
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
      setMessage({ type: 'success', text: 'Ideias geradas com sucesso!' })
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
          <h3 className="text-sm font-medium mb-2">Nenhuma configuração LLM</h3>
          <p className="text-xs text-muted-foreground text-center">
            Configure um provedor LLM para gerar ideias
          </p>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Lightbulb className="h-4 w-4" />
          Gerar Ideias Virais
        </CardTitle>
        <CardDescription className="text-xs">
          Descubra ideias de conteúdo com potencial viral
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
                <SelectValue placeholder={loadingNiches ? 'Carregando...' : 'Selecione o nicho'} />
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
                <SelectValue placeholder={!selectedNicheId ? 'Selecione o nicho antes' : 'Selecione o subnicho'} />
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
            <Label htmlFor="idea-content-type" className="text-xs font-medium">Tipo de Conteúdo</Label>
            <Select value={ideaRequest.content_type} onValueChange={(value) => setIdeaRequest(prev => ({ ...prev, content_type: value }))}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue placeholder="Tipo" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="video">Vídeo</SelectItem>
                <SelectItem value="series">Série</SelectItem>
                <SelectItem value="shorts">Shorts</SelectItem>
                <SelectItem value="tutorial">Tutorial</SelectItem>
                <SelectItem value="review">Review</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label htmlFor="idea-count" className="text-xs font-medium">Quantidade</Label>
            <Input
              id="idea-count"
              type="number"
              value={ideaRequest.count || ''}
              onChange={(e) => setIdeaRequest(prev => ({ ...prev, count: parseInt(e.target.value) }))}
              placeholder="5"
              className="h-8 text-xs"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="idea-language" className="text-xs font-medium">Idioma</Label>
            <Select value={ideaRequest.language || 'pt-br'} onValueChange={(value) => setIdeaRequest(prev => ({ ...prev, language: value }))}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue placeholder="Idioma" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="pt-br">Português (BR)</SelectItem>
                <SelectItem value="pt-pt">Português (PT)</SelectItem>
                <SelectItem value="en">English</SelectItem>
                <SelectItem value="es">Español</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label htmlFor="llm-config" className="text-xs font-medium">Provedor LLM</Label>
            <Select value={selectedConfig} onValueChange={setSelectedConfig}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue placeholder="Selecione" />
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

        <Button onClick={handleGenerateIdeas} disabled={loading} className="w-full h-8 text-xs">
          {loading ? (
            <>
              <Loader2 className="mr-1 h-3 w-3 animate-spin" />
              Gerando...
            </>
          ) : (
            <>
              <Lightbulb className="mr-1 h-3 w-3" />
              Gerar Ideias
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

        {ideasResult && (
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Clock className="h-3 w-3" />
              Tokens: {ideasResult.metadata.tokens_used.toLocaleString()}
            </div>
            <div className="space-y-3 max-h-80 overflow-y-auto">
              {ideasResult.ideas.map((idea, index) => (
                <Card key={index}>
                  <CardContent className="pt-3 pb-3">
                    <div className="flex items-start justify-between mb-2">
                      <h4 className="text-xs font-semibold">{idea.title}</h4>
                      <div className="flex items-center gap-2">
                        <Badge variant={idea.difficulty === 'easy' ? 'default' : idea.difficulty === 'medium' ? 'secondary' : 'destructive'} className="text-xs px-1.5 py-0.5">
                          {idea.difficulty}
                        </Badge>
                        <div className="flex items-center gap-1 text-xs">
                          <TrendingUp className="h-3 w-3" />
                          {idea.viral_potential}%
                        </div>
                      </div>
                    </div>
                    <p className="text-xs text-muted-foreground mb-2">{idea.description}</p>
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
  )
}
