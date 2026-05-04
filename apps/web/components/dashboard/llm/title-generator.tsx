'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { 
  Hash, 
  Loader2, 
  CheckCircle, 
  XCircle,
  Clock
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { t } from '@/lib/i18n/translate'
import {
  generateVideoTitles,
  getNiches,
  getSubnichesByNicheId,
  type TitleGenerationRequest,
  type TitleGenerationResponse,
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

interface TitleGeneratorProps {
  configs: LLMConfig[]
  niche?: string
  subniche?: string
  /** Resultado da última geração (persistido ao trocar de aba). */
  initialResult?: TitleGenerationResponse | null
  onTitlesGenerated?: (titles: TitleGenerationResponse) => void
}

export function TitleGenerator({ configs, niche, subniche, initialResult, onTitlesGenerated }: TitleGeneratorProps) {
  const scriptLocaleOptions = useScriptLocaleOptions()
  const [selectedConfig, setSelectedConfig] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [titleRequest, setTitleRequest] = useState<Partial<TitleGenerationRequest>>({
    topic: '',
    niche: niche || '',
    subniche: subniche || '',
    count: 5,
    language: 'pt-BR'
  })
  const [titlesResult, setTitlesResult] = useState<TitleGenerationResponse | null>(null)

  const [nichesList, setNichesList] = useState<NicheWithScore[]>([])
  const [subnichesList, setSubnichesList] = useState<SubnicheWithScore[]>([])
  const [selectedNicheId, setSelectedNicheId] = useState<string>('')
  const [selectedSubnicheId, setSelectedSubnicheId] = useState<string>('')
  const [loadingNiches, setLoadingNiches] = useState(true)

  const displayResult = titlesResult ?? initialResult ?? null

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
          setTitleRequest((prev) => ({ ...prev, niche: res.niches[0].name }))
        }
      })
      .catch(() => setNichesList([]))
      .finally(() => setLoadingNiches(false))
  }, [])

  useEffect(() => {
    if (!selectedNicheId) {
      setSubnichesList([])
      setSelectedSubnicheId('')
      setTitleRequest((prev) => ({ ...prev, subniche: '' }))
      return
    }
    getSubnichesByNicheId(Number(selectedNicheId), { limit: 100 })
      .then((res) => {
        setSubnichesList(res.subniches)
        if (res.subniches.length > 0 && subniche) {
          const match = res.subniches.find((s) => s.name === subniche)
          if (match) {
            setSelectedSubnicheId(String(match.id))
            setTitleRequest((prev) => ({ ...prev, subniche: match.name }))
          } else {
            setSelectedSubnicheId(String(res.subniches[0].id))
            setTitleRequest((prev) => ({ ...prev, subniche: res.subniches[0].name }))
          }
        } else if (res.subniches.length > 0) {
          setSelectedSubnicheId(String(res.subniches[0].id))
          setTitleRequest((prev) => ({ ...prev, subniche: res.subniches[0].name }))
        } else {
          setSelectedSubnicheId('')
          setTitleRequest((prev) => ({ ...prev, subniche: '' }))
        }
      })
      .catch(() => {
        setSubnichesList([])
        setSelectedSubnicheId('')
        setTitleRequest((prev) => ({ ...prev, subniche: '' }))
      })
  }, [selectedNicheId])

  const getSelectedConfig = () => configs.find(c => c.id === selectedConfig)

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
        subniche: titleRequest.subniche || undefined,
        target_audience: titleRequest.target_audience,
        keywords: titleRequest.keywords,
        count: titleRequest.count || 5,
        provider: config?.provider,
        model: config?.model
      }

      const result = await generateVideoTitles(request)
      setTitlesResult(result)
      setMessage({ type: 'success', text: t('llmGen.titlesGeneratedSuccess', 'Títulos gerados com sucesso!') })
      onTitlesGenerated?.(result)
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
          <Hash className="h-8 w-8 text-muted-foreground mb-3" />
          <h3 className="text-sm font-medium mb-2">{t('pages.llm.noConfigTitle', 'Nenhuma configuração LLM')}</h3>
          <p className="text-xs text-muted-foreground text-center">
            Configure um provedor LLM para gerar títulos
          </p>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Hash className="h-4 w-4" />
          Gerar Títulos Otimizados
        </CardTitle>
        <CardDescription className="text-xs">
          Crie títulos atraentes otimizados para YouTube SEO
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="title-niche" className="text-xs font-medium">Niche</Label>
            <Select
              value={selectedNicheId}
              onValueChange={(id) => {
                setSelectedNicheId(id)
                const n = nichesList.find((x) => String(x.id) === id)
                setTitleRequest((prev) => ({ ...prev, niche: n?.name ?? '' }))
              }}
              disabled={loadingNiches}
            >
              <SelectTrigger id="title-niche" className="h-8 text-xs">
                <SelectValue placeholder={loadingNiches ? t('common.loading', 'Carregando...') : t('llmGen.selectNiche', 'Selecione o nicho')} />
              </SelectTrigger>
              <SelectContent>
                {nichesList.map((n) => (
                  <SelectItem key={n.id} value={String(n.id)} className="text-xs">{n.name}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label htmlFor="title-subniche" className="text-xs font-medium">Subniche</Label>
            <Select
              value={selectedSubnicheId}
              onValueChange={(id) => {
                setSelectedSubnicheId(id)
                const s = subnichesList.find((x) => String(x.id) === id)
                setTitleRequest((prev) => ({ ...prev, subniche: s?.name ?? '' }))
              }}
              disabled={!selectedNicheId || subnichesList.length === 0}
            >
              <SelectTrigger id="title-subniche" className="h-8 text-xs">
                <SelectValue placeholder={!selectedNicheId ? t('llmGen.selectNicheFirst', 'Selecione o nicho antes') : t('llmGen.selectSubniche', 'Selecione o subnicho')} />
              </SelectTrigger>
              <SelectContent>
                {subnichesList.map((s) => (
                  <SelectItem key={s.id} value={String(s.id)} className="text-xs">{s.name}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="title-topic" className="text-xs font-medium">{t('llmGen.topicLabel', 'Tópico')}</Label>
            <Input
              id="title-topic"
              value={titleRequest.topic || ''}
              onChange={(e) => setTitleRequest(prev => ({ ...prev, topic: e.target.value }))}
              placeholder={t('llmGen.titleExamplePlaceholder', 'Ex: Como aprender programação do zero')}
              className="h-8 text-xs"
            />
          </div>
          <div>
            <Label htmlFor="title-count" className="text-xs font-medium">Quantidade</Label>
            <Input
              id="title-count"
              type="number"
              value={titleRequest.count || ''}
              onChange={(e) => setTitleRequest(prev => ({ ...prev, count: parseInt(e.target.value) }))}
              placeholder="5"
              className="h-8 text-xs"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="title-language" className="text-xs font-medium">Idioma</Label>
            <Select value={titleRequest.language || 'pt-BR'} onValueChange={(value) => setTitleRequest(prev => ({ ...prev, language: value }))}>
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

        <Button onClick={handleGenerateTitles} disabled={loading} className="w-full h-8 text-xs">
          {loading ? (
            <>
              <Loader2 className="mr-1 h-3 w-3 animate-spin" />
              Gerando...
            </>
          ) : (
            <>
              <Hash className="mr-1 h-3 w-3" />
              Gerar Títulos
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
            <div className="flex items-center justify-between">
              <span className="text-xs text-muted-foreground">{t('llmGen.resultKeptHint', 'Resultado mantido ao trocar de aba — gere novamente só se quiser refazer.')}</span>
              {displayResult.metadata?.tokens_used != null && (
                <span className="flex items-center gap-1 text-xs text-muted-foreground">
                  <Clock className="h-3 w-3" />
                  {Number(displayResult.metadata.tokens_used).toLocaleString()} tokens
                </span>
              )}
            </div>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {(displayResult.titles ?? []).map((title, index) => (
                <div key={index} className="bg-muted p-2 rounded-lg">
                  <p className="text-xs font-medium">{index + 1}. {title}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
