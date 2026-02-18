'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { 
  Zap, 
  Settings,
  Loader2,
  CheckCircle,
  XCircle
} from 'lucide-react'
import { API_BASE_URL } from '@/lib/api/config'
import { getStoredToken } from '@/lib/api/auth'
import { ScriptGenerator } from './script-generator'
import { TitleGenerator } from './title-generator'
import { IdeaGenerator } from './idea-generator'

interface LLMConfig {
  id: string
  provider: string
  display_name: string
  model: string
  available_models: string[]
}

interface LLMContentPanelProps {
  niche?: string
  subniche?: string
  onContentGenerated?: (type: 'script' | 'titles' | 'ideas', content: any) => void
  compact?: boolean
}

export function LLMContentPanel({ niche, subniche, onContentGenerated, compact = false }: LLMContentPanelProps) {
  const [configs, setConfigs] = useState<LLMConfig[]>([])
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  useEffect(() => {
    fetchLLMConfigs()
  }, [])

  useEffect(() => {
    if (niche) {
      // Atualizar os componentes quando niche/subniche mudam
    }
  }, [niche, subniche])

  const fetchLLMConfigs = async () => {
    try {
      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`
      
      const response = await fetch(`${API_BASE_URL}/api/starter/llm-configs`, {
        method: 'GET',
        headers
      })

      if (response.ok) {
        const data = await response.json()
        setConfigs(data.configs || [])
      }
    } catch (error) {
      console.error('Error fetching LLM configs:', error)
      setMessage({ type: 'error', text: 'Erro ao carregar configurações LLM' })
    } finally {
      setLoading(false)
    }
  }

  const handleContentGenerated = (type: 'script' | 'titles' | 'ideas', content: any) => {
    setMessage({ type: 'success', text: `Conteúdo gerado com sucesso!` })
    onContentGenerated?.(type, content)
  }

  if (loading) {
    return (
      <Card>
        <CardContent className="flex flex-col items-center justify-center py-8">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground mb-3" />
          <p className="text-xs text-muted-foreground">Carregando configurações...</p>
        </CardContent>
      </Card>
    )
  }

  if (configs.length === 0) {
    return (
      <Card>
        <CardContent className="flex flex-col items-center justify-center py-8">
          <Settings className="h-8 w-8 text-muted-foreground mb-3" />
          <h3 className="text-sm font-medium mb-2">Nenhuma configuração LLM</h3>
          <p className="text-xs text-muted-foreground text-center mb-4">
            Configure um provedor LLM para gerar conteúdo
          </p>
          <Button onClick={() => window.location.href = '/dashboard/llm-configs'} className="h-8 text-xs">
            Configurar LLM
          </Button>
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className={compact ? "pb-3" : ""}>
          <CardTitle className={compact ? "flex items-center gap-2 text-sm" : "flex items-center gap-2"}>
            <Zap className={compact ? "h-4 w-4" : "h-5 w-5"} />
            Gerador de Conteúdo AI
          </CardTitle>
          {!compact && (
            <CardDescription className="text-xs">
              Use seus provedores LLM configurados para gerar scripts, títulos e ideias
            </CardDescription>
          )}
        </CardHeader>
        <CardContent>
          <Tabs defaultValue="script" className="w-full">
            <TabsList className={compact ? "grid w-full grid-cols-3 h-8" : "grid w-full grid-cols-3"}>
              <TabsTrigger value="script" className={compact ? "text-xs" : ""}>
                Script
              </TabsTrigger>
              <TabsTrigger value="titles" className={compact ? "text-xs" : ""}>
                Títulos
              </TabsTrigger>
              <TabsTrigger value="ideas" className={compact ? "text-xs" : ""}>
                Ideias
              </TabsTrigger>
            </TabsList>

            <TabsContent value="script" className="mt-4">
              <ScriptGenerator 
                configs={configs}
                niche={niche}
                subniche={subniche}
                onScriptGenerated={(content) => handleContentGenerated('script', content)}
              />
            </TabsContent>

            <TabsContent value="titles" className="mt-4">
              <TitleGenerator 
                configs={configs}
                niche={niche}
                onTitlesGenerated={(content) => handleContentGenerated('titles', content)}
              />
            </TabsContent>

            <TabsContent value="ideas" className="mt-4">
              <IdeaGenerator 
                configs={configs}
                niche={niche}
                subniche={subniche}
                onIdeasGenerated={(content) => handleContentGenerated('ideas', content)}
              />
            </TabsContent>
          </Tabs>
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
    </div>
  )
}
