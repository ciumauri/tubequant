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
import {
  generateVideoTitles,
  type TitleGenerationRequest,
  type TitleGenerationResponse
} from '@/lib/api/starter'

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
  onTitlesGenerated?: (titles: TitleGenerationResponse) => void
}

export function TitleGenerator({ configs, niche, onTitlesGenerated }: TitleGeneratorProps) {
  const [selectedConfig, setSelectedConfig] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [titleRequest, setTitleRequest] = useState<Partial<TitleGenerationRequest>>({
    topic: '',
    niche: niche || '',
    count: 5,
    language: 'pt-br'
  })
  const [titlesResult, setTitlesResult] = useState<TitleGenerationResponse | null>(null)

  useEffect(() => {
    if (configs.length > 0) {
      setSelectedConfig(configs[0].id)
    }
  }, [configs])

  const getSelectedConfig = () => configs.find(c => c.id === selectedConfig)

  const handleGenerateTitles = async () => {
    if (!titleRequest.topic || !titleRequest.niche) {
      setMessage({ type: 'error', text: 'Preencha tópico e niche' })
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
      setMessage({ type: 'success', text: 'Títulos gerados com sucesso!' })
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
          <h3 className="text-sm font-medium mb-2">Nenhuma configuração LLM</h3>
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
        <div>
          <Label htmlFor="title-topic" className="text-xs font-medium">Tópico</Label>
          <Input
            id="title-topic"
            value={titleRequest.topic || ''}
            onChange={(e) => setTitleRequest(prev => ({ ...prev, topic: e.target.value }))}
            placeholder="Ex: Como aprender programação do zero"
            className="h-8 text-xs"
          />
        </div>
        
        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="title-niche" className="text-xs font-medium">Niche</Label>
            <Input
              id="title-niche"
              value={titleRequest.niche || ''}
              onChange={(e) => setTitleRequest(prev => ({ ...prev, niche: e.target.value }))}
              placeholder="Ex: Tecnologia"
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
            <Select value={titleRequest.language || 'pt-br'} onValueChange={(value) => setTitleRequest(prev => ({ ...prev, language: value }))}>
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

        {titlesResult && (
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Clock className="h-3 w-3" />
              Tokens: {titlesResult.metadata.tokens_used.toLocaleString()}
            </div>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {titlesResult.titles.map((title, index) => (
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
