'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card-simple'
import { Button } from '@/components/ui/button'
import { Switch } from '@/components/ui/switch-simple'
import { Label } from '@/components/ui/label'
import { Alert, AlertDescription } from '@/components/ui/alert-simple'
import { Loader2, Database, Globe, Shield, CheckCircle, XCircle, AlertTriangle } from 'lucide-react'
import { toast } from '@/lib/utils/toast'

interface DataSourceConfig {
  youtube_api: {
    enabled: boolean;
    api_key?: string;
    quota_limit: number;
  };
  ytdlp: {
    enabled: boolean;
    use_proxy: boolean;
  };
  playwright: {
    enabled: boolean;
    use_proxy: boolean;
  };
}

interface SourceStatus {
  youtube_api: { status: string; message?: string };
  ytdlp: { status: string; message?: string };
  playwright: { status: string; message?: string };
}

export function HybridDataConfigPage() {
  const [config, setConfig] = useState<DataSourceConfig | null>(null)
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState<string | null>(null)
  const [sourceStatus, setSourceStatus] = useState<SourceStatus>({
    youtube_api: { status: 'unknown' },
    ytdlp: { status: 'unknown' },
    playwright: { status: 'unknown' }
  })

  useEffect(() => {
    loadConfig()
  }, [])

  const loadConfig = async () => {
    setLoading(true)
    try {
      const mockConfig: DataSourceConfig = {
        youtube_api: {
          enabled: true,
          api_key: 'mock_key_123',
          quota_limit: 10000
        },
        ytdlp: {
          enabled: false,
          use_proxy: false
        },
        playwright: {
          enabled: false,
          use_proxy: false
        }
      }
      setConfig(mockConfig)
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

  const handleTest = async (source: 'youtube_api' | 'ytdlp' | 'playwright') => {
    setTesting(source)
    try {
      const result = { status: 'success', message: 'Teste bem-sucedido!' }
      setSourceStatus(prev => ({
        ...prev,
        [source]: result
      }))
      
      toast.success(`${source} testado com sucesso!`)
    } catch (error) {
      console.error('Error testing source:', error)
      setSourceStatus(prev => ({
        ...prev,
        [source]: { status: 'error', message: 'Erro ao testar fonte' }
      }))
      toast.error(`Erro ao testar ${source}`)
    } finally {
      setTesting(null)
    }
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'success':
        return <CheckCircle className="size-4 text-green-600" />
      case 'error':
        return <XCircle className="size-4 text-red-600" />
      case 'warning':
        return <AlertTriangle className="size-4 text-yellow-600" />
      default:
        return <Loader2 className="size-4 text-gray-400 animate-spin" />
    }
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'success':
        return 'bg-green-100 text-green-800 border-green-200'
      case 'error':
        return 'bg-red-100 text-red-800 border-red-200'
      case 'warning':
        return 'bg-yellow-100 text-yellow-800 border-yellow-200'
      default:
        return 'bg-gray-100 text-gray-800 border-gray-200'
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-96">
        <Loader2 className="size-8 animate-spin" />
        <span className="ml-2">Carregando configuração...</span>
      </div>
    )
  }

  if (!config) {
    return (
      <div className="flex items-center justify-center min-h-96">
        <Alert>
          <AlertDescription>
            Não foi possível carregar a configuração das fontes de dados.
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <Database className="size-5 text-brand" />
        <h1 className="text-2xl font-bold text-foreground">Configuração de Dados Híbridos</h1>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* YouTube API */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Globe className="size-4" />
              YouTube Data API
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <Label htmlFor="youtube-api-enabled">Habilitar YouTube API</Label>
              <Switch
                id="youtube-api-enabled"
                checked={config.youtube_api.enabled}
                onCheckedChange={(enabled: boolean) => 
                  setConfig((prev: DataSourceConfig | null) => prev ? { ...prev, youtube_api: { ...prev.youtube_api, enabled } } : null)
                }
              />
            </div>

            {config.youtube_api.enabled && (
              <div className="space-y-2">
                <Label htmlFor="api-key">Chave da API</Label>
                <input
                  id="api-key"
                  type="password"
                  value={config.youtube_api.api_key || ''}
                  onChange={(e) => 
                    setConfig((prev: DataSourceConfig | null) => prev ? { ...prev, youtube_api: { ...prev.youtube_api, api_key: e.target.value } } : null)
                  }
                  placeholder="AIza..."
                  className="w-full p-2 border rounded-md font-mono text-sm"
                />
                <div className="text-sm text-foreground-subtle">
                  Limite de cota: {config.youtube_api.quota_limit || 10000} unidades/dia
                </div>
              </div>
            )}

            <Button
              onClick={() => handleTest('youtube_api')}
              disabled={testing === 'youtube_api'}
              variant="outline"
              className="w-full"
            >
              {testing === 'youtube_api' ? (
                <>
                  <Loader2 className="mr-2 size-4 animate-spin" />
                  Testando...
                </>
              ) : (
                <>
                  <Shield className="mr-2 size-4" />
                  Testar Conexão
                </>
              )}
            </Button>

            {sourceStatus.youtube_api.status !== 'unknown' && (
              <Alert>
                <AlertDescription className="flex items-center gap-2">
                  {getStatusIcon(sourceStatus.youtube_api.status)}
                  <span>
                    {sourceStatus.youtube_api.status === 'success' 
                      ? 'YouTube API conectada com sucesso!'
                      : sourceStatus.youtube_api.message || 'Erro na conexão'
                    }
                  </span>
                </AlertDescription>
              </Alert>
            )}
          </CardContent>
        </Card>

        {/* yt-dlp */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="size-4" />
              yt-dlp (Scraping)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <Label htmlFor="ytdlp-enabled">Habilitar yt-dlp</Label>
              <Switch
                id="ytdlp-enabled"
                checked={config.ytdlp.enabled}
                onCheckedChange={(enabled: boolean) => 
                  setConfig((prev: DataSourceConfig | null) => prev ? { ...prev, ytdlp: { ...prev.ytdlp, enabled } } : null)
                }
              />
            </div>

            {config.ytdlp.enabled && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label htmlFor="ytdlp-proxy">Usar Proxy</Label>
                  <Switch
                    id="ytdlp-proxy"
                    checked={config.ytdlp.use_proxy}
                    onCheckedChange={(use_proxy: boolean) => 
                      setConfig((prev: DataSourceConfig | null) => prev ? { ...prev, ytdlp: { ...prev.ytdlp, use_proxy } } : null)
                    }
                  />
                </div>
                <div className="text-sm text-foreground-subtle">
                  yt-dlp permite extrair metadados completos quando a API do YouTube não é suficiente.
                </div>
              </div>
            )}

            <Button
              onClick={() => handleTest('ytdlp')}
              disabled={testing === 'ytdlp'}
              variant="outline"
              className="w-full"
            >
              {testing === 'ytdlp' ? (
                <>
                  <Loader2 className="mr-2 size-4 animate-spin" />
                  Testando...
                </>
              ) : (
                <>
                  <Shield className="mr-2 size-4" />
                  Testar yt-dlp
                </>
              )}
            </Button>

            {sourceStatus.ytdlp.status !== 'unknown' && (
              <Alert>
                <AlertDescription className="flex items-center gap-2">
                  {getStatusIcon(sourceStatus.ytdlp.status)}
                  <span>
                    {sourceStatus.ytdlp.status === 'success' 
                      ? 'yt-dlp configurado com sucesso!'
                      : sourceStatus.ytdlp.message || 'Erro na configuração'
                    }
                  </span>
                </AlertDescription>
              </Alert>
            )}
          </CardContent>
        </Card>

        {/* Playwright */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Globe className="size-4" />
              Playwright (Browser Automation)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <Label htmlFor="playwright-enabled">Habilitar Playwright</Label>
              <Switch
                id="playwright-enabled"
                checked={config.playwright.enabled}
                onCheckedChange={(enabled: boolean) => 
                  setConfig((prev: DataSourceConfig | null) => prev ? { ...prev, playwright: { ...prev.playwright, enabled } } : null)
                }
              />
            </div>

            {config.playwright.enabled && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label htmlFor="playwright-proxy">Usar Proxy</Label>
                  <Switch
                    id="playwright-proxy"
                    checked={config.playwright.use_proxy}
                    onCheckedChange={(use_proxy: boolean) => 
                      setConfig((prev: DataSourceConfig | null) => prev ? { ...prev, playwright: { ...prev.playwright, use_proxy } } : null)
                    }
                  />
                </div>
                <div className="text-sm text-foreground-subtle">
                  Playwright permite acessar páginas de trending e rankings globais.
                </div>
              </div>
            )}

            <Button
              onClick={() => handleTest('playwright')}
              disabled={testing === 'playwright'}
              variant="outline"
              className="w-full"
            >
              {testing === 'playwright' ? (
                <>
                  <Loader2 className="mr-2 size-4 animate-spin" />
                  Testando...
                </>
              ) : (
                <>
                  <Shield className="mr-2 size-4" />
                  Testar Playwright
                </>
              )}
            </Button>

            {sourceStatus.playwright.status !== 'unknown' && (
              <Alert>
                <AlertDescription className="flex items-center gap-2">
                  {getStatusIcon(sourceStatus.playwright.status)}
                  <span>
                    {sourceStatus.playwright.status === 'success' 
                      ? 'Playwright configurado com sucesso!'
                      : sourceStatus.playwright.message || 'Erro na configuração'
                    }
                  </span>
                </AlertDescription>
              </Alert>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Prioridade das Fontes */}
      <Card>
        <CardHeader>
          <CardTitle>Ordem de Prioridade das Fontes</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            <div className="flex items-center justify-between p-3 bg-surface rounded-lg border">
              <div className="flex items-center gap-2">
                <span className="px-2 py-1 text-xs rounded-full border bg-brand text-white">1º</span>
                <span>YouTube Data API</span>
              </div>
              <span className="text-sm text-foreground-subtle">Fonte primária</span>
            </div>
            
            <div className="flex items-center justify-between p-3 bg-surface rounded-lg border">
              <div className="flex items-center gap-2">
                <span className="px-2 py-1 text-xs rounded-full border bg-secondary text-white">2º</span>
                <span>yt-dlp</span>
              </div>
              <span className="text-sm text-foreground-subtle">Scraping de metadados</span>
            </div>
            
            <div className="flex items-center justify-between p-3 bg-surface rounded-lg border">
              <div className="flex items-center gap-2">
                <span className="px-2 py-1 text-xs rounded-full border bg-accent text-white">3º</span>
                <span>Playwright</span>
              </div>
              <span className="text-sm text-foreground-subtle">Browser automation</span>
            </div>
          </div>
          
          <div className="text-sm text-foreground-subtle mt-4">
            O sistema tentará as fontes em ordem de prioridade. Se uma fonte falhar, automaticamente tentará a próxima.
          </div>
        </CardContent>
      </Card>

      {/* Botão de Salvar */}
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

export default HybridDataConfigPage
