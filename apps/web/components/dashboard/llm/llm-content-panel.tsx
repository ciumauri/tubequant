'use client'

import { useState, useEffect } from 'react'
import Link from 'next/link'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  Zap,
  Settings,
  Loader2,
  CheckCircle,
  XCircle,
  Sparkles,
  FileText,
  Type,
  Lightbulb,
} from 'lucide-react'
import { API_BASE_URL } from '@/lib/api/config'
import { getStoredToken } from '@/lib/api/auth'
import { ScriptGenerator } from './script-generator'
import { TitleGenerator } from './title-generator'
import { IdeaGenerator } from './idea-generator'
import type { ScriptGenerationResponse } from '@/lib/api/starter'
import type { TitleGenerationResponse } from '@/lib/api/starter'
import type { IdeaGenerationResponse } from '@/lib/api/starter'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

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
  /** Título/tópico vindo da URL (ex.: ao clicar em "Gerar Roteiro" no Modelar Canal). Abre na aba Script e pré-preenche. */
  initialTitle?: string
  /** Nome do canal de referência (contexto opcional da URL). */
  initialChannel?: string
  /** Estilo de gancho (hook_style na URL: negativo, descoberta, contra_intuitivo, beneficio, pergunta). */
  initialHookStyle?: import('@/lib/hook-templates').HookStyle
  onContentGenerated?: (type: 'script' | 'titles' | 'ideas', content: any) => void
  compact?: boolean
}

export function LLMContentPanel({ niche, subniche, initialTitle, initialChannel, initialHookStyle, onContentGenerated, compact = false }: LLMContentPanelProps) {
  useLocale()
  const [configs, setConfigs] = useState<LLMConfig[]>([])
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  /** Resultados persistidos: ao trocar de aba o conteúdo gerado continua visível (evita gastar tokens de novo). */
  const [persistedScript, setPersistedScript] = useState<ScriptGenerationResponse | null>(null)
  const [persistedTitles, setPersistedTitles] = useState<TitleGenerationResponse | null>(null)
  const [persistedIdeas, setPersistedIdeas] = useState<IdeaGenerationResponse | null>(null)

  useEffect(() => {
    fetchLLMConfigs()
  }, [])

  const fetchLLMConfigs = async () => {
    try {
      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const response = await fetch(`${API_BASE_URL}/api/starter/llm-configs`, {
        method: 'GET',
        headers,
      })

      if (response.ok) {
        const data = await response.json()
        setConfigs(data.configs || [])
      }
    } catch (error) {
      console.error('Error fetching LLM configs:', error)
      setMessage({ type: 'error', text: t('pages.llm.loadError', 'Erro ao carregar configurações LLM') })
    } finally {
      setLoading(false)
    }
  }

  const handleContentGenerated = (type: 'script' | 'titles' | 'ideas', content: any) => {
    if (type === 'script') setPersistedScript(content)
    else if (type === 'titles') setPersistedTitles(content)
    else if (type === 'ideas') setPersistedIdeas(content)
    setMessage({ type: 'success', text: t('pages.llm.contentGeneratedSuccess', 'Conteúdo gerado com sucesso!') })
    onContentGenerated?.(type, content)
  }

  const pageHeader = null

  if (loading) {
    if (compact) {
      return (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-8">
            <Loader2 className="mb-3 h-6 w-6 animate-spin text-muted-foreground" />
            <p className="text-xs text-muted-foreground">{t('pages.llm.loadingConfig', 'Carregando configurações...')}</p>
          </CardContent>
        </Card>
      )
    }
    return (
      <div data-slot="gerador-conteudo-page" className="flex flex-col gap-6">
        {pageHeader}
        <div className="flex items-center justify-center rounded-xl border border-border bg-surface-raised py-12">
          <div className="flex flex-col items-center gap-3">
            <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
            <p className="text-sm text-foreground-subtle">{t('pages.llm.loadingConfig', 'Carregando configurações...')}</p>
          </div>
        </div>
      </div>
    )
  }

  if (configs.length === 0) {
    if (compact) {
      return (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-8">
            <Settings className="mb-3 h-8 w-8 text-muted-foreground" />
            <h3 className="mb-2 text-sm font-medium">{t('pages.llm.noConfigTitle', 'Nenhuma configuração LLM')}</h3>
            <p className="mb-4 text-center text-xs text-muted-foreground">
              {t('pages.llm.noConfigDesc', 'Configure um provedor LLM para gerar conteúdo')}
            </p>
            <Button asChild size="sm">
              <Link href="/dashboard/configuracoes">{t('pages.llm.goToSettings', 'Configurar LLM')}</Link>
            </Button>
          </CardContent>
        </Card>
      )
    }
    return (
      <div data-slot="gerador-conteudo-page" className="flex flex-col gap-6">
        {pageHeader}
        <div className="rounded-xl border border-border bg-surface-raised p-8 text-center">
          <Settings className="mx-auto size-10 text-foreground-subtle" />
          <h3 className="mt-4 text-sm font-medium text-foreground">{t('pages.llm.noConfigTitle', 'Nenhuma configuração LLM')}</h3>
          <p className="mt-1 text-sm text-foreground-subtle">
            {t('pages.llm.noConfigDesc', 'Configure um provedor de IA em Configurações para usar o gerador de scripts, títulos e ideias.')}
          </p>
          <Button asChild className="mt-6">
            <Link href="/dashboard/configuracoes">{t('pages.llm.goToSettings', 'Ir para Configurações')}</Link>
          </Button>
        </div>
      </div>
    )
  }

  const tabsContent = (
    <Tabs defaultValue="script" className="w-full">
      <TabsList className={compact ? 'grid h-9 w-full grid-cols-3' : 'grid h-10 w-full grid-cols-3'} role="tablist">
        <TabsTrigger value="script" className="gap-2" role="tab">
          <FileText className="size-4 shrink-0" />
          Script
        </TabsTrigger>
        <TabsTrigger value="titles" className="gap-2" role="tab">
          <Type className="size-4 shrink-0" />
          {t('pages.llm.titlesTab', 'Títulos')}
        </TabsTrigger>
        <TabsTrigger value="ideas" className="gap-2" role="tab">
          <Lightbulb className="size-4 shrink-0" />
          Ideias
        </TabsTrigger>
      </TabsList>

      <TabsContent value="script" className="mt-5">
        <ScriptGenerator
          configs={configs}
          niche={niche}
          subniche={subniche}
          initialTopic={initialTitle}
          initialChannel={initialChannel}
          initialHookStyle={initialHookStyle}
          initialResult={persistedScript}
          onScriptGenerated={(content) => handleContentGenerated('script', content)}
        />
      </TabsContent>

      <TabsContent value="titles" className="mt-5">
        <TitleGenerator
          configs={configs}
          niche={niche}
          subniche={subniche}
          initialResult={persistedTitles}
          onTitlesGenerated={(content) => handleContentGenerated('titles', content)}
        />
      </TabsContent>

      <TabsContent value="ideas" className="mt-5">
        <IdeaGenerator
          configs={configs}
          niche={niche}
          subniche={subniche}
          initialResult={persistedIdeas}
          onIdeasGenerated={(content) => handleContentGenerated('ideas', content)}
        />
      </TabsContent>
    </Tabs>
  )

  if (compact) {
    return (
      <div className="space-y-4">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-sm">
              <Zap className="h-4 w-4" />
              {t('pages.llm.contentGeneratorTitle', 'Gerador de Conteúdo AI')}
            </CardTitle>
          </CardHeader>
          <CardContent>{tabsContent}</CardContent>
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

  return (
    <div data-slot="gerador-conteudo-page" className="flex flex-col gap-6">
      {pageHeader}

      <div className="rounded-xl border border-border bg-surface-raised p-5 sm:p-6">
        {tabsContent}
      </div>

      {message && (
        <Alert variant={message.type === 'success' ? 'default' : 'destructive'} className="mt-2">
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
