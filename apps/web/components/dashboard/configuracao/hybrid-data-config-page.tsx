'use client'

import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { CheckCircle, Database, Globe, Loader2, Eye, EyeOff, Music2, Mic } from 'lucide-react'
import { Switch } from '@/components/ui/switch'
import { toast } from '@/lib/utils/toast'
import { t } from '@/lib/i18n/translate'
import {
  SourceCard,
  PriorityList,
  type DataSourceConfig,
  type SourceStatus,
  type DataSourceKey,
} from '@/components/dashboard/configuracao/hybrid-data-config'
import type { AudioAPIConfig, AudioProviderId } from '@/lib/api/hybrid-config'
import {
  getHybridConfig,
  saveHybridConfig,
  testDataSource,
  getSourcesStatus,
  type HybridConfig,
  type SourcesStatus
} from '@/lib/api/hybrid-config'

const SUNO_CONFIG_DEFAULT = { enabled: false, api_key: undefined as string | undefined }

const AUDIO_CONFIG_DEFAULT: AudioAPIConfig = {
  enabled: false,
  provider: 'elevenlabs',
  provider_config: {},
}

const KOKORO_LANG_OPTIONS: { id: string; name: string }[] = [
  { id: 'p', name: 'PT-BR' },
  { id: 'a', name: 'EN-US' },
  { id: 'b', name: 'EN-GB' },
  { id: 'e', name: 'ES' },
  { id: 'f', name: 'FR' },
  { id: 'h', name: 'Hindi' },
  { id: 'i', name: 'IT' },
  { id: 'j', name: 'JA' },
  { id: 'z', name: 'ZH' },
]

// Usar os tipos locais para compatibilidade
type LocalSourceStatus = {
  youtube_api: { status: string; message?: string }
  ytdlp: { status: string; message?: string }
  playwright: { status: string; message?: string }
}

export function HybridDataConfigPage() {
  const [config, setConfig] = useState<HybridConfig | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState<string | null>(null)
  const [showApiKey, setShowApiKey] = useState(false)
  const [sourceStatus, setSourceStatus] = useState<LocalSourceStatus>({
    youtube_api: { status: 'unknown', message: '' },
    ytdlp: { status: 'unknown', message: '' },
    playwright: { status: 'unknown', message: '' },
  })

  useEffect(() => {
    loadConfig()
    // Removido loadStatus() para não sobrescrever o status do teste
  }, [])

  const loadConfig = async () => {
    setLoading(true)
    try {
      const data = await getHybridConfig()
      // Garantir que priority tenha valores default
      const configWithDefaults = {
        youtube_api: {
          ...data.youtube_api,
          priority: data.youtube_api.priority ?? 1
        },
        ytdlp: {
          ...data.ytdlp,
          priority: data.ytdlp.priority ?? 2
        },
        playwright: {
          ...data.playwright,
          priority: data.playwright.priority ?? 3
        },
        suno_api: data.suno_api ?? SUNO_CONFIG_DEFAULT,
        audio_api: data.audio_api ?? AUDIO_CONFIG_DEFAULT,
      }
      setConfig(configWithDefaults)
    } catch (error) {
      console.error('Error loading config:', error)
      toast.error(t('hybridData.loadError', 'Erro ao carregar configuração'))
    } finally {
      setLoading(false)
    }
  }

  const loadStatus = async () => {
    try {
      const status = await getSourcesStatus()
      setSourceStatus(status)
    } catch (error) {
      console.error('Error loading status:', error)
    }
  }

  const handleSave = async () => {
    if (!config) return
    setSaving(true)
    try {
      await saveHybridConfig(config)
      toast.success(t('hybridData.saveSuccess', 'Configuração salva com sucesso!'))
      // Não recarregar status aqui para não sobrescrever o status do teste
    } catch (error) {
      console.error('Error saving config:', error)
      toast.error(t('hybridData.saveError', 'Erro ao salvar configuração'))
    } finally {
      setSaving(false)
    }
  }

  const handleTest = async (source: DataSourceKey) => {
    console.log(`=== Iniciando teste para ${source} ===`)
    setTesting(source)
    
    try {
      const result = await testDataSource(source)
      console.log(`=== Resultado do teste ${source}:`, result)
      
      // Forçar atualização do estado de forma explícita
      const newSourceStatus = {
        status: result.status,
        message: result.status === 'success' ? '' : result.message
      }
      
      console.log(`=== Novo status para ${source}:`, newSourceStatus)
      
      setSourceStatus(prev => {
        const updated = {
          ...prev,
          [source]: newSourceStatus
        }
        console.log('=== Estado completo após update:', updated)
        return updated
      })
      
      // Mostrar toast apenas se realmente for sucesso
      if (result.status === 'success') {
        toast.success(t('hybridData.testSuccess', '{{source}} testado com sucesso!').replace('{{source}}', source))
      } else {
        toast.error(t('hybridData.testFail', 'Falha no teste de {{source}}: {{message}}')
          .replace('{{source}}', source === 'youtube_api' ? t('hybridData.sourceYouTubeApi', 'YouTube Data API') : source === 'ytdlp' ? t('hybridData.sourceYtdlp', 'yt-dlp') : t('hybridData.sourcePlaywright', 'Playwright'))
          .replace('{{message}}', result.message))
      }
    } catch (error) {
      console.error('Error testing source:', error)
      setSourceStatus(prev => ({
        ...prev,
        [source]: { status: 'error', message: t('hybridData.testSourceError', 'Erro ao testar fonte') }
      }))
      toast.error(t('hybridData.testError', 'Erro ao testar {{source}}').replace('{{source}}', source))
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
      <div className="flex flex-col gap-6">
        <div
          className="card-neon flex flex-col items-center justify-center rounded-xl border bg-surface-raised py-16"
          data-slot="hybrid-data-loading"
        >
          <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
          <p className="mt-3 text-sm text-foreground-subtle">{t('pages.llm.loadingConfig', 'Carregando configuração...')}</p>
        </div>
      </div>
    )
  }

  if (!config) {
    return (
      <div className="flex flex-col gap-6">
        <div
          className="card-neon rounded-xl border bg-surface-raised p-6"
          data-slot="hybrid-data-error"
        >
          <Alert variant="destructive">
            <AlertDescription>
              {t('hybridData.loadConfigError', 'Não foi possível carregar a configuração das fontes de dados. Tente novamente mais tarde.')}
            </AlertDescription>
          </Alert>
        </div>
      </div>
    )
  }

  return (
    <div className="flex min-w-0 flex-col gap-6" data-slot="hybrid-data-config-page">
      <div className="card-neon flex flex-col gap-4 rounded-xl border bg-surface-raised p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="text-sm font-semibold text-foreground">{t('hybridData.configTitle', 'Configuração de Dados Híbridos')}</h3>
            <p className="mt-0.5 text-xs text-foreground-subtle">
              {t('hybridData.configDesc', 'Defina as fontes de dados (API do YouTube, yt-dlp, Playwright) e a ordem de prioridade para metadados.')}
            </p>
          </div>
          <Button
            onClick={handleSave}
            disabled={saving}
            size="sm"
            className="shrink-0 gap-2"
          >
            {saving ? (
              <>
                <Loader2 className="size-4 animate-spin" />
                {t('hybridData.saving', 'Salvando…')}
              </>
            ) : (
              <>
                <CheckCircle className="size-4" />
                {t('hybridData.saveButton', 'Salvar configuração')}
              </>
            )}
          </Button>
        </div>

        <div className="grid min-w-0 gap-6 pt-2 lg:grid-cols-2">
        <SourceCard
          title={t('hybridData.sourceYouTubeApi', 'YouTube Data API')}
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
            <Label htmlFor="api-key">{t('hybridData.apiKeyLabel', 'Chave da API')}</Label>
            <div className="relative">
              <input
                id="api-key"
                type={showApiKey ? "text" : "password"}
                value={config.youtube_api.api_key ?? ''}
                onChange={(e) => {
                  const apiKey = e.target.value
                  updateConfig('youtube_api', (prev) => ({ ...prev, api_key: apiKey }))
                }}
                placeholder="AIza..."
                className="w-full rounded-md border border-border bg-surface p-2 pr-10 font-mono text-sm"
              />
              <button
                type="button"
                onClick={() => setShowApiKey(!showApiKey)}
                className="absolute right-2 top-1/2 transform -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors"
                tabIndex={-1}
              >
                {showApiKey ? (
                  <EyeOff className="h-4 w-4" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
              </button>
            </div>
            <div className="text-sm text-muted-foreground">
              {t('hybridData.quotaLimit', 'Limite de cota: {{limit}} unidades/dia').replace('{{limit}}', String(config.youtube_api.quota_limit ?? 10000))}
            </div>
          </div>
        </SourceCard>

        <SourceCard
          title={t('hybridData.sourceYtdlp', 'yt-dlp')}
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
              <Label htmlFor="ytdlp-proxy">{t('hybridData.useProxy', 'Usar Proxy')}</Label>
              <Switch
                id="ytdlp-proxy"
                checked={config.ytdlp.use_proxy}
                onCheckedChange={(use_proxy: boolean) =>
                  updateConfig('ytdlp', (prev) => ({ ...prev, use_proxy }))
                }
              />
            </div>
            <div className="text-sm text-muted-foreground">
              {t('hybridData.ytdlpDesc', 'yt-dlp permite extrair metadados completos quando a API do YouTube não é suficiente.')}
            </div>
          </div>
        </SourceCard>

        <SourceCard
          title={t('hybridData.sourcePlaywright', 'Playwright')}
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
              <Label htmlFor="playwright-proxy">{t('hybridData.useProxy', 'Usar Proxy')}</Label>
              <Switch
                id="playwright-proxy"
                checked={config.playwright.use_proxy}
                onCheckedChange={(use_proxy: boolean) =>
                  updateConfig('playwright', (prev) => ({ ...prev, use_proxy }))
                }
              />
            </div>
            <div className="text-sm text-muted-foreground">
              {t('hybridData.playwrightDesc', 'Playwright permite acessar páginas de trending e rankings globais.')}
            </div>
          </div>
        </SourceCard>

        <div
          className="rounded-xl border border-border bg-surface/50 p-5"
          data-slot="hybrid-source-suno"
        >
          <div className="flex items-center gap-2">
            <Music2 className="size-4 text-foreground" />
            <span className="text-sm font-medium text-foreground">{t('hybridData.sourceSunoApi', 'Suno API (BYOK)')}</span>
          </div>
          <div className="mt-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Label htmlFor="suno-enabled" className="min-w-0">
                {t('hybridData.enableSource', 'Habilitar {{source}}').replace('{{source}}', t('hybridData.sourceSunoApi', 'Suno API (BYOK)'))}
              </Label>
              <Switch
                id="suno-enabled"
                checked={config.suno_api.enabled}
                onCheckedChange={(enabled) =>
                  setConfig((prev) => prev ? { ...prev, suno_api: { ...prev.suno_api, enabled } } : null)
                }
              />
            </div>
            {config.suno_api.enabled && (
              <div className="space-y-2">
                <Label htmlFor="suno-api-key">{t('hybridData.sunoApiKeyLabel', 'Chave da API Suno')}</Label>
                <div className="relative">
                  <input
                    id="suno-api-key"
                    type={showApiKey ? 'text' : 'password'}
                    value={config.suno_api.api_key ?? ''}
                    onChange={(e) =>
                      setConfig((prev) => prev ? { ...prev, suno_api: { ...prev.suno_api, api_key: e.target.value } } : null)
                    }
                    placeholder="sk-..."
                    className="w-full rounded-md border border-border bg-surface p-2 pr-10 font-mono text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground transition-colors hover:text-foreground"
                    tabIndex={-1}
                  >
                    {showApiKey ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </button>
                </div>
                <p className="text-xs text-muted-foreground">
                  {t('hybridData.sunoApiHint', 'Use sua própria chave da API Suno para Music Studio e Remix. Se desativado, usa a chave do servidor.')}
                </p>
              </div>
            )}
          </div>
        </div>

        <div
          className="rounded-xl border border-border bg-surface/50 p-5"
          data-slot="hybrid-source-audio"
        >
          <div className="flex items-center gap-2">
            <Mic className="size-4 text-foreground" />
            <span className="text-sm font-medium text-foreground">{t('hybridData.sourceAudioApi', 'Áudio TTS (BYOK)')}</span>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            {t(
              'hybridData.audioApiDesc',
              'ElevenLabs, AWS Polly, Noiz.ai (API) ou Kokoro (TTS local, sem chave). Use esta secção para BYOK / preferências do Kit Viral.',
            )}
          </p>
          <div className="mt-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Label htmlFor="audio-enabled" className="min-w-0">
                {t('hybridData.enableSource', 'Habilitar {{source}}').replace('{{source}}', t('hybridData.sourceAudioApi', 'Áudio TTS (BYOK)'))}
              </Label>
              <Switch
                id="audio-enabled"
                checked={config.audio_api?.enabled ?? false}
                onCheckedChange={(enabled) =>
                  setConfig((prev) => prev ? { ...prev, audio_api: { ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT), enabled } } : null)
                }
              />
            </div>
            {config.audio_api?.enabled && (
              <div className="space-y-3">
                <div>
                  <Label htmlFor="audio-provider">{t('hybridData.audioProvider', 'Provedor')}</Label>
                  <select
                    id="audio-provider"
                    value={
                      config.audio_api.provider === 'aws_polly'
                        ? 'aws_polly'
                        : config.audio_api.provider === 'noiz_ai'
                          ? 'noiz_ai'
                          : config.audio_api.provider === 'kokoro'
                            ? 'kokoro'
                            : 'elevenlabs'
                    }
                    onChange={(e) =>
                      setConfig((prev) => prev ? { ...prev, audio_api: { ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT), provider: e.target.value as AudioProviderId } } : null)
                    }
                    className="mt-1 w-full rounded-md border border-border bg-surface p-2 text-sm"
                  >
                    <option value="elevenlabs">ElevenLabs</option>
                    <option value="aws_polly">AWS Polly</option>
                    <option value="noiz_ai">Noiz.ai</option>
                    <option value="kokoro">Kokoro (local)</option>
                  </select>
                </div>
                <div>
                  <Label htmlFor="audio-voice-id">{t('hybridData.audioVoiceId', 'Voice ID')}</Label>
                  <input
                    id="audio-voice-id"
                    type="text"
                    value={config.audio_api.voice_id ?? ''}
                    onChange={(e) =>
                      setConfig((prev) => prev ? { ...prev, audio_api: { ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT), voice_id: e.target.value } } : null)
                    }
                    placeholder="pNInz6obpg8ndEao7m8p" className="mt-1 w-full rounded-md border border-border bg-surface p-2 font-mono text-sm"
                  />
                  <p className="mt-1 text-xs text-muted-foreground">
                    {config.audio_api.provider === 'kokoro'
                      ? t('hybridData.audioKokoroVoiceHint', 'Nome da voz Kokoro (ex.: pf_dora, af_heart).')
                      : t('hybridData.audioVoiceHint', 'ID da voz (ex.: ElevenLabs, Polly).')}
                  </p>
                </div>
                {config.audio_api.provider === 'kokoro' && (
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <Label htmlFor="audio-kokoro-lang">{t('hybridData.kokoroLang', 'Idioma (lang_code)')}</Label>
                      <select
                        id="audio-kokoro-lang"
                        value={String((config.audio_api.voice_settings as Record<string, string> | undefined)?.lang_code ?? 'p')}
                        onChange={(e) =>
                          setConfig((prev) =>
                            prev
                              ? {
                                  ...prev,
                                  audio_api: {
                                    ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT),
                                    voice_settings: {
                                      ...(typeof prev.audio_api?.voice_settings === 'object' && prev.audio_api.voice_settings
                                        ? prev.audio_api.voice_settings
                                        : {}),
                                      lang_code: e.target.value,
                                    },
                                  },
                                }
                              : null,
                          )
                        }
                        className="mt-1 w-full rounded-md border border-border bg-surface p-2 text-sm"
                      >
                        {KOKORO_LANG_OPTIONS.map((o) => (
                          <option key={o.id} value={o.id}>
                            {o.name} ({o.id})
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <Label htmlFor="audio-kokoro-speed">{t('hybridData.kokoroSpeed', 'Velocidade')}</Label>
                      <input
                        id="audio-kokoro-speed"
                        type="number"
                        min={0.5}
                        max={2}
                        step={0.1}
                        value={Number((config.audio_api.voice_settings as Record<string, number> | undefined)?.speed ?? 1)}
                        onChange={(e) => {
                          const n = parseFloat(e.target.value)
                          setConfig((prev) =>
                            prev
                              ? {
                                  ...prev,
                                  audio_api: {
                                    ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT),
                                    voice_settings: {
                                      ...(typeof prev.audio_api?.voice_settings === 'object' && prev.audio_api.voice_settings
                                        ? prev.audio_api.voice_settings
                                        : {}),
                                      speed: Number.isFinite(n) ? n : 1,
                                    },
                                  },
                                }
                              : null,
                          )
                        }}
                        className="mt-1 w-full rounded-md border border-border bg-surface p-2 text-sm"
                      />
                    </div>
                  </div>
                )}
                <div className="space-y-2">
                  <Label>{t('hybridData.audioApiKeys', 'Credenciais (API keys)')}</Label>
                  {config.audio_api.provider === 'elevenlabs' && (
                    <div>
                      <input
                        type={showApiKey ? 'text' : 'password'}
                        value={config.audio_api.provider_config?.elevenlabs?.api_key ?? ''}
                        onChange={(e) =>
                          setConfig((prev) => prev ? { ...prev, audio_api: { ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT), provider_config: { ...(prev.audio_api?.provider_config ?? {}), elevenlabs: { api_key: e.target.value } } } } : null)
                        }
                        placeholder="sk-..."
                        className="w-full rounded-md border border-border bg-surface p-2 font-mono text-sm"
                      />
                    </div>
                  )}
                  {config.audio_api.provider === 'aws_polly' && (
                    <div className="space-y-2">
                      <input
                        type={showApiKey ? 'text' : 'password'}
                        value={config.audio_api.provider_config?.aws_polly?.access_key ?? ''}
                        onChange={(e) =>
                          setConfig((prev) => prev ? { ...prev, audio_api: { ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT), provider_config: { ...(prev.audio_api?.provider_config ?? {}), aws_polly: { ...(prev.audio_api?.provider_config?.aws_polly ?? {}), access_key: e.target.value } } } } : null)
                        }
                        placeholder="Access Key"
                        className="w-full rounded-md border border-border bg-surface p-2 font-mono text-sm"
                      />
                      <input
                        type={showApiKey ? 'text' : 'password'}
                        value={config.audio_api.provider_config?.aws_polly?.secret_key ?? ''}
                        onChange={(e) =>
                          setConfig((prev) => prev ? { ...prev, audio_api: { ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT), provider_config: { ...(prev.audio_api?.provider_config ?? {}), aws_polly: { ...(prev.audio_api?.provider_config?.aws_polly ?? {}), secret_key: e.target.value } } } } : null)
                        }
                        placeholder="Secret Key"
                        className="w-full rounded-md border border-border bg-surface p-2 font-mono text-sm"
                      />
                      <input
                        type="text"
                        value={config.audio_api.provider_config?.aws_polly?.region ?? 'us-east-1'}
                        onChange={(e) =>
                          setConfig((prev) => prev ? { ...prev, audio_api: { ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT), provider_config: { ...(prev.audio_api?.provider_config ?? {}), aws_polly: { ...(prev.audio_api?.provider_config?.aws_polly ?? {}), region: e.target.value } } } } : null)
                        }
                        placeholder="Region"
                        className="w-full rounded-md border border-border bg-surface p-2 font-mono text-sm"
                      />
                    </div>
                  )}
                  {config.audio_api.provider === 'noiz_ai' && (
                    <input
                      type={showApiKey ? 'text' : 'password'}
                      value={config.audio_api.provider_config?.noiz_ai?.api_key ?? ''}
                      onChange={(e) =>
                        setConfig((prev) => prev ? { ...prev, audio_api: { ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT), provider_config: { ...(prev.audio_api?.provider_config ?? {}), noiz_ai: { api_key: e.target.value } } } } : null)
                      }
                      placeholder="API Key"
                      className="w-full rounded-md border border-border bg-surface p-2 font-mono text-sm"
                    />
                  )}
                  {config.audio_api.provider === 'kokoro' && (
                    <div>
                      <Label htmlFor="audio-kokoro-device" className="text-xs text-muted-foreground">
                        {t('hybridData.kokoroDevice', 'Device PyTorch (opcional: cpu, cuda, mps)')}
                      </Label>
                      <input
                        id="audio-kokoro-device"
                        type="text"
                        value={config.audio_api.provider_config?.kokoro?.device ?? ''}
                        onChange={(e) =>
                          setConfig((prev) =>
                            prev
                              ? {
                                  ...prev,
                                  audio_api: {
                                    ...(prev.audio_api ?? AUDIO_CONFIG_DEFAULT),
                                    provider_config: {
                                      ...(prev.audio_api?.provider_config ?? {}),
                                      kokoro: { ...(prev.audio_api?.provider_config?.kokoro ?? {}), device: e.target.value },
                                    },
                                  },
                                }
                              : null,
                          )
                        }
                        placeholder="cpu"
                        className="mt-1 w-full rounded-md border border-border bg-surface p-2 font-mono text-sm"
                      />
                      <p className="mt-1 text-xs text-muted-foreground">
                        {t(
                          'hybridData.kokoroHint',
                          'Sem API key: o modelo corre no servidor. Requer dependências (kokoro, espeak-ng) conforme a documentação.',
                        )}
                      </p>
                    </div>
                  )}
                  <button
                    type="button"
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="text-xs text-muted-foreground hover:text-foreground"
                  >
                    {showApiKey ? t('hybridData.hideKeys', 'Ocultar') : t('hybridData.showKeys', 'Mostrar')} chaves
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
        </div>
      </div>

      <PriorityList
        config={config}
        onConfigChange={(newDataConfig) => {
          setConfig((prev) => (prev ? { ...prev, ...newDataConfig } : null))
        }}
      />
    </div>
  )
}
