'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { 
  Play, 
  FileText, 
  Loader2, 
  CheckCircle, 
  XCircle,
  Clock
} from 'lucide-react'
import { cn } from '@/lib/utils'
import {
  generateVideoScript,
  type ScriptGenerationRequest,
  type ScriptGenerationResponse
} from '@/lib/api/starter'

interface LLMConfig {
  id: string
  provider: string
  display_name: string
  model: string
  available_models: string[]
}

interface ScriptGeneratorProps {
  configs: LLMConfig[]
  niche?: string
  subniche?: string
  onScriptGenerated?: (script: ScriptGenerationResponse) => void
}

export function ScriptGenerator({ configs, niche, subniche, onScriptGenerated }: ScriptGeneratorProps) {
  const [selectedConfig, setSelectedConfig] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [scriptRequest, setScriptRequest] = useState<Partial<ScriptGenerationRequest>>({
    niche: niche || '',
    subniche: subniche || '',
    duration_minutes: 10,
    style: 'educational',
    language: 'pt-br'
  })
  const [scriptResult, setScriptResult] = useState<ScriptGenerationResponse | null>(null)

  useEffect(() => {
    if (configs.length > 0) {
      setSelectedConfig(configs[0].id)
    }
  }, [configs])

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
      setMessage({ type: 'success', text: 'Script gerado com sucesso!' })
      onScriptGenerated?.(result)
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
          <FileText className="h-8 w-8 text-muted-foreground mb-3" />
          <h3 className="text-sm font-medium mb-2">Nenhuma configuração LLM</h3>
          <p className="text-xs text-muted-foreground text-center">
            Configure um provedor LLM para gerar scripts
          </p>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <FileText className="h-4 w-4" />
          Gerar Script de Vídeo
        </CardTitle>
        <CardDescription className="text-xs">
          Crie um script detalhado para seu vídeo
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="script-niche" className="text-xs font-medium">Niche</Label>
            <Input
              id="script-niche"
              value={scriptRequest.niche || ''}
              onChange={(e) => setScriptRequest(prev => ({ ...prev, niche: e.target.value }))}
              placeholder="Ex: Tecnologia"
              className="h-8 text-xs"
            />
          </div>
          <div>
            <Label htmlFor="script-subniche" className="text-xs font-medium">Subniche</Label>
            <Input
              id="script-subniche"
              value={scriptRequest.subniche || ''}
              onChange={(e) => setScriptRequest(prev => ({ ...prev, subniche: e.target.value }))}
              placeholder="Ex: Programação"
              className="h-8 text-xs"
            />
          </div>
        </div>
        
        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="script-duration" className="text-xs font-medium">Duração (min)</Label>
            <Input
              id="script-duration"
              type="number"
              value={scriptRequest.duration_minutes || ''}
              onChange={(e) => setScriptRequest(prev => ({ ...prev, duration_minutes: parseInt(e.target.value) }))}
              placeholder="10"
              className="h-8 text-xs"
            />
          </div>
          <div>
            <Label htmlFor="script-language" className="text-xs font-medium">Idioma</Label>
            <Select value={scriptRequest.language || 'pt-br'} onValueChange={(value) => setScriptRequest(prev => ({ ...prev, language: value }))}>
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
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label htmlFor="script-style" className="text-xs font-medium">Estilo</Label>
            <Select value={scriptRequest.style} onValueChange={(value) => setScriptRequest(prev => ({ ...prev, style: value }))}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue placeholder="Estilo" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="educational">Educacional</SelectItem>
                <SelectItem value="entertainment">Entretenimento</SelectItem>
                <SelectItem value="tutorial">Tutorial</SelectItem>
                <SelectItem value="review">Review</SelectItem>
                <SelectItem value="vlog">Vlog</SelectItem>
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

        <Button onClick={handleGenerateScript} disabled={loading} className="w-full h-8 text-xs">
          {loading ? (
            <>
              <Loader2 className="mr-1 h-3 w-3 animate-spin" />
              Gerando...
            </>
          ) : (
            <>
              <Play className="mr-1 h-3 w-3" />
              Gerar Script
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

        {scriptResult && (
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Clock className="h-3 w-3" />
              Tokens: {scriptResult.metadata.tokens_used.toLocaleString()}
            </div>
            <div className="bg-muted p-3 rounded-lg max-h-60 overflow-y-auto">
              <pre className="whitespace-pre-wrap text-xs">{scriptResult.script}</pre>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
