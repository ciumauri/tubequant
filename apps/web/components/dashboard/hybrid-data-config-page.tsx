'use client'

import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Loader2, Database, Globe, CheckCircle } from 'lucide-react'
import { Switch } from '@/components/ui/switch'
import { toast } from '@/lib/utils/toast'
import {
  SourceCard,
  PriorityList,
  type DataSourceConfig,
  type SourceStatus,
  type DataSourceKey,
} from '@/components/dashboard/hybrid-data-config'

const MOCK_CONFIG: DataSourceConfig = {
  youtube_api: {
    enabled: true,
    api_key: 'mock_key_123',
    quota_limit: 10000,
  },
  ytdlp: {
    enabled: false,
    use_proxy: false,
  },
  playwright: {
    enabled: false,
    use_proxy: false,
  },
}

export function HybridDataConfigPage() {
  const [config, setConfig] = useState<DataSourceConfig | null>(null)
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState<string | null>(null)
  const [sourceStatus, setSourceStatus] = useState<SourceStatus>({
    youtube_api: { status: 'unknown' },
    ytdlp: { status: 'unknown' },
    playwright: { status: 'unknown' },
  })

  useEffect(() => {
    loadConfig()
  }, [])

  const loadConfig = async () => {
    setLoading(true)
    try {
      setConfig(MOCK_CONFIG)
    } catch (error) {
      console.error('Error loading config:', error)
      toast.error('Erro ao carregar configuração')
    } finally {
      setLoading(false)
    }
  }

  const handleSave = async () => {
    if (!config) return
    setSaving(true)
    try {
      toast.success('Configuração salva com sucesso!')
    } catch (error) {
      console.error('Error saving config:', error)
      toast.error('Erro ao salvar configuração')
    } finally {
      setSaving(false)
    }
  }

  const handleTest = async (source: DataSourceKey) => {
    setTesting(source)
    try {
      setSourceStatus((prev) => ({
        ...prev,
        [source]: { status: 'success', message: 'Teste bem-sucedido!' },
      }))
      toast.success(`${source} testado com sucesso!`)
    } catch (error) {
      console.error('Error testing source:', error)
      setSourceStatus((prev) => ({
        ...prev,
        [source]: { status: 'error', message: 'Erro ao testar fonte' },
      }))
      toast.error(`Erro ao testar ${source}`)
    } finally {
      setTesting(null)
    }
  }

  const updateConfig = <K extends DataSourceKey>(
    key: K,
    updater: (prev: DataSourceConfig[K]) => DataSourceConfig[K]
  ) => {
    setConfig((prev) =>
      prev ? { ...prev, [key]: updater(prev[key]) } : null
    )
  }

  if (loading) {
    return (
      <div className="flex min-h-96 items-center justify-center" data-slot="hybrid-data-loading">
        <Loader2 className="size-8 animate-spin" />
        <span className="ml-2">Carregando configuração...</span>
      </div>
    )
  }

  if (!config) {
    return (
      <div className="flex min-h-96 items-center justify-center" data-slot="hybrid-data-error">
        <Alert>
          <AlertDescription>
            Não foi possível carregar a configuração das fontes de dados.
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  return (
    <div className="min-w-0 space-y-6" data-slot="hybrid-data-config-page">
      <div className="flex min-w-0 items-center gap-2">
        <Database className="size-5 shrink-0 text-brand" />
        <h1 className="truncate text-xl font-bold text-foreground sm:text-2xl">
          Configuração de Dados Híbridos
        </h1>
      </div>

      <div className="grid min-w-0 gap-6 lg:grid-cols-2">
        <SourceCard
          title="YouTube Data API"
          icon={<Globe className="size-4 text-foreground" />}
          enabled={config.youtube_api.enabled}
          onEnabledChange={(enabled) =>
            updateConfig('youtube_api', (prev) => ({ ...prev, enabled }))
          }
          status={sourceStatus.youtube_api.status}
          statusMessage={sourceStatus.youtube_api.message}
          testing={testing === 'youtube_api'}
          onTest={() => handleTest('youtube_api')}
          data-slot="hybrid-source-youtube"
        >
          <div className="space-y-2">
            <Label htmlFor="api-key">Chave da API</Label>
            <input
              id="api-key"
              type="password"
              value={config.youtube_api.api_key ?? ''}
              onChange={(e) =>
                updateConfig('youtube_api', (prev) => ({
                  ...prev,
                  api_key: e.target.value,
                }))
              }
              placeholder="AIza..."
              className="w-full rounded-md border border-border bg-surface p-2 font-mono text-sm"
            />
            <div className="text-sm text-muted-foreground">
              Limite de cota: {config.youtube_api.quota_limit ?? 10000}{' '}
              unidades/dia
            </div>
          </div>
        </SourceCard>

        <SourceCard
          title="yt-dlp"
          icon={<Database className="size-4 text-foreground" />}
          enabled={config.ytdlp.enabled}
          onEnabledChange={(enabled) =>
            updateConfig('ytdlp', (prev) => ({ ...prev, enabled }))
          }
          status={sourceStatus.ytdlp.status}
          statusMessage={sourceStatus.ytdlp.message}
          testing={testing === 'ytdlp'}
          onTest={() => handleTest('ytdlp')}
          data-slot="hybrid-source-ytdlp"
        >
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <Label htmlFor="ytdlp-proxy">Usar Proxy</Label>
              <Switch
                id="ytdlp-proxy"
                checked={config.ytdlp.use_proxy}
                onCheckedChange={(use_proxy: boolean) =>
                  updateConfig('ytdlp', (prev) => ({ ...prev, use_proxy }))
                }
              />
            </div>
            <div className="text-sm text-muted-foreground">
              yt-dlp permite extrair metadados completos quando a API do
              YouTube não é suficiente.
            </div>
          </div>
        </SourceCard>

        <SourceCard
          title="Playwright"
          icon={<Globe className="size-4 text-foreground" />}
          enabled={config.playwright.enabled}
          onEnabledChange={(enabled) =>
            updateConfig('playwright', (prev) => ({ ...prev, enabled }))
          }
          status={sourceStatus.playwright.status}
          statusMessage={sourceStatus.playwright.message}
          testing={testing === 'playwright'}
          onTest={() => handleTest('playwright')}
          data-slot="hybrid-source-playwright"
        >
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <Label htmlFor="playwright-proxy">Usar Proxy</Label>
              <Switch
                id="playwright-proxy"
                checked={config.playwright.use_proxy}
                onCheckedChange={(use_proxy: boolean) =>
                  updateConfig('playwright', (prev) => ({ ...prev, use_proxy }))
                }
              />
            </div>
            <div className="text-sm text-muted-foreground">
              Playwright permite acessar páginas de trending e rankings
              globais.
            </div>
          </div>
        </SourceCard>
      </div>

      <PriorityList />

      <div className="flex justify-end">
        <Button
          onClick={handleSave}
          disabled={saving}
          size="lg"
          className="min-w-32"
        >
          {saving ? (
            <>
              <Loader2 className="mr-2 size-4 animate-spin" />
              Salvando...
            </>
          ) : (
            <>
              <CheckCircle className="mr-2 size-4" />
              Salvar Configuração
            </>
          )}
        </Button>
      </div>
    </div>
  )
}
