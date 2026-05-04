'use client'

import { useState, useEffect, useMemo } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Dialog, DialogContent, DialogFooter } from '@/components/ui/dialog'
import {
  Plus,
  Trash2,
  Edit,
  CheckCircle,
  XCircle,
  Loader2,
  Eye,
  EyeOff,
  Power,
  Star,
  Mic,
  TestTube,
  Copy,
} from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import {
  listAudioProviders,
  listAudioConfigs,
  createAudioConfig,
  updateAudioConfig,
  getAudioConfigCredentials,
  deleteAudioConfig,
  toggleAudioConfig,
  setPrimaryAudioConfig,
  testAudioConnection,
  testAudioGeneration,
  fetchAudioAsBlobUrl,
  type AudioConfig,
  type AudioProvider,
  type AudioProviderVoice,
} from '@/lib/api/audio'

const PROVIDER_CREDENTIALS: Record<string, { label: string; key: string; type?: string }[]> = {
  elevenlabs: [{ label: 'API Key', key: 'api_key', type: 'password' }],
  aws_polly: [
    { label: 'Access Key', key: 'access_key', type: 'password' },
    { label: 'Secret Key', key: 'secret_key', type: 'password' },
    { label: 'Region', key: 'region' },
  ],
  noiz_ai: [{ label: 'API Key', key: 'api_key', type: 'password' }],
  kokoro: [{ label: 'Device (cpu / cuda / mps, opcional)', key: 'device' }],
}

/** Códigos de idioma do pipeline Kokoro (KPipeline) — alinhar com a voz escolhida. */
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

function kokoroVoicesForLang(
  voices: AudioProviderVoice[] | undefined,
  langCode: string | undefined,
): AudioProviderVoice[] {
  const lang = (langCode || 'p').trim().toLowerCase().slice(0, 1) || 'p'
  const list = voices ?? []
  return list.filter((v) => {
    const hint = v.lang_hint
    return hint === undefined || hint === lang
  })
}

function SettingsSection({
  title,
  description,
  children,
}: {
  title: string
  description: string
  children: React.ReactNode
}) {
  return (
    <div className="card-neon flex flex-col gap-4 rounded-xl border bg-surface-raised p-6">
      <div>
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        <p className="mt-0.5 text-xs text-foreground-subtle">{description}</p>
      </div>
      {children}
    </div>
  )
}

export function AudioConfigs() {
  useLocale()
  const [providers, setProviders] = useState<AudioProvider[]>([])
  const [configs, setConfigs] = useState<AudioConfig[]>([])
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [deleteModalOpen, setDeleteModalOpen] = useState(false)
  const [configToDelete, setConfigToDelete] = useState<string | null>(null)
  const [deleteLoading, setDeleteLoading] = useState(false)
  const [togglingConfig, setTogglingConfig] = useState<string | null>(null)
  const [settingPrimary, setSettingPrimary] = useState<string | null>(null)
  const [showAddForm, setShowAddForm] = useState(false)
  const [editingConfig, setEditingConfig] = useState<AudioConfig | null>(null)
  const [showEditForm, setShowEditForm] = useState(false)
  const [showCreds, setShowCreds] = useState(false)
  const [showEditCreds, setShowEditCreds] = useState(false)
  const [testingConnection, setTestingConnection] = useState(false)
  const [testingAudio, setTestingAudio] = useState(false)
  const [cloningConfigId, setCloningConfigId] = useState<string | null>(null)

  const [newConfig, setNewConfig] = useState<{
    provider_id: string
    display_name: string
    credentials: Record<string, string>
    voice_id: string
    model_id: string
    voice_settings: Record<string, string>
  }>({
    provider_id: '',
    display_name: '',
    credentials: {},
    voice_id: '',
    model_id: '',
    voice_settings: {},
  })

  const [editConfig, setEditConfig] = useState<{
    display_name: string
    credentials: Record<string, string>
    voice_id: string
    model_id: string
    voice_settings: Record<string, string>
  }>({
    display_name: '',
    credentials: {},
    voice_id: '',
    model_id: '',
    voice_settings: {},
  })

  const kokoroVoicesNew = useMemo(
    () =>
      kokoroVoicesForLang(
        providers.find((p) => p.id === 'kokoro')?.voices,
        newConfig.voice_settings?.lang_code,
      ),
    [providers, newConfig.voice_settings?.lang_code],
  )

  const kokoroVoicesEdit = useMemo(
    () =>
      kokoroVoicesForLang(
        providers.find((p) => p.id === 'kokoro')?.voices,
        editConfig.voice_settings?.lang_code,
      ),
    [providers, editConfig.voice_settings?.lang_code],
  )

  useEffect(() => {
    if (newConfig.provider_id !== 'kokoro' || kokoroVoicesNew.length === 0) return
    const allowed = new Set(kokoroVoicesNew.map((v) => v.id))
    if (newConfig.voice_id && !allowed.has(newConfig.voice_id)) {
      setNewConfig((prev) => ({
        ...prev,
        voice_id: kokoroVoicesNew[0]?.id ?? prev.voice_id,
      }))
    }
  }, [newConfig.provider_id, newConfig.voice_id, kokoroVoicesNew])

  useEffect(() => {
    if (!showEditForm || !editingConfig || editingConfig.provider_id !== 'kokoro') return
    if (kokoroVoicesEdit.length === 0) return
    const allowed = new Set(kokoroVoicesEdit.map((v) => v.id))
    if (editConfig.voice_id && !allowed.has(editConfig.voice_id)) {
      setEditConfig((prev) => ({
        ...prev,
        voice_id: kokoroVoicesEdit[0]?.id ?? prev.voice_id,
      }))
    }
  }, [
    showEditForm,
    editingConfig?.provider_id,
    editingConfig?.id,
    editConfig.voice_id,
    kokoroVoicesEdit,
  ])

  useEffect(() => {
    fetchData()
  }, [])

  const fetchData = async () => {
    try {
      setLoading(true)
      const [provRes, configsRes] = await Promise.all([
        listAudioProviders(),
        listAudioConfigs(),
      ])
      setProviders(provRes.providers)
      setConfigs(configsRes)
    } catch {
      setMessage({ type: 'error', text: t('audioConfigs.loadError', 'Erro ao carregar configurações') })
    } finally {
      setLoading(false)
    }
  }

  const getCredsForProvider = (providerId: string) =>
    PROVIDER_CREDENTIALS[providerId] || [{ label: 'API Key', key: 'api_key', type: 'password' }]

  const handleTestConnection = async () => {
    const isEdit = !!editingConfig
    const providerId = isEdit ? editingConfig!.provider_id : newConfig.provider_id
    const creds = (isEdit ? editConfig.credentials : newConfig.credentials) as Record<string, string>
    const credsObj: Record<string, unknown> = {}
    getCredsForProvider(providerId).forEach(({ key }) => {
      const v = creds[key]
      if (v !== undefined && v !== '') credsObj[key] = v
    })
    if (!credsObj.api_key) {
      setMessage({ type: 'error', text: t('audioConfigs.apiKeyRequired', 'API Key é obrigatória') })
      return
    }
    if (providerId !== 'elevenlabs' && providerId !== 'noiz_ai') {
      setMessage({ type: 'error', text: t('audioConfigs.testOnlyElevenNoiz', 'Teste disponível apenas para ElevenLabs e Noiz.ai') })
      return
    }
    setTestingConnection(true)
    setMessage(null)
    try {
      const res = await testAudioConnection(providerId, credsObj)
      let text = res.message
      if (!res.success && res.debug) {
        text += ` [Status: ${res.debug.status}, Proxy: ${res.debug.used_proxy ? 'sim' : 'não'}${res.debug.body_preview ? `, Resposta: ${res.debug.body_preview}` : ''}]`
      }
      setMessage({ type: res.success ? 'success' : 'error', text })
    } catch (e: unknown) {
      setMessage({ type: 'error', text: e instanceof Error ? e.message : String(e) })
    } finally {
      setTestingConnection(false)
    }
  }

  const handleTestAudio = async () => {
    const isEdit = !!editingConfig
    const providerId = isEdit ? editingConfig!.provider_id : newConfig.provider_id
    const creds = (isEdit ? editConfig.credentials : newConfig.credentials) as Record<string, string>
    const voiceId = (isEdit ? editConfig.voice_id : newConfig.voice_id) || ''
    const modelId = (isEdit ? editConfig.model_id : newConfig.model_id) || undefined
    const voiceSettings = (isEdit ? editConfig.voice_settings : newConfig.voice_settings) || {}

    const credsObj: Record<string, unknown> = {}
    getCredsForProvider(providerId).forEach(({ key }) => {
      const v = creds[key]
      if (v !== undefined && v !== '') credsObj[key] = v
    })
    if (providerId === 'aws_polly') {
      if (!credsObj.access_key || !credsObj.secret_key) {
        setMessage({ type: 'error', text: t('audioConfigs.awsCredsRequired', 'Access Key e Secret Key são obrigatórios') })
        return
      }
    } else if (!credsObj.api_key && providerId !== 'kokoro') {
      setMessage({ type: 'error', text: t('audioConfigs.apiKeyRequired', 'API Key é obrigatória') })
      return
    }
    if (providerId === 'kokoro' && !voiceId?.trim()) {
      setMessage({ type: 'error', text: t('audioConfigs.kokoroVoiceRequired', 'Nome da voz Kokoro é obrigatório') })
      return
    }
    if (providerId === 'elevenlabs' && !voiceId?.trim()) {
      setMessage({ type: 'error', text: t('audioConfigs.voiceIdRequired', 'Voice ID é obrigatório para ElevenLabs') })
      return
    }
    if (
      providerId !== 'elevenlabs' &&
      providerId !== 'noiz_ai' &&
      providerId !== 'aws_polly' &&
      providerId !== 'kokoro'
    ) {
      setMessage({
        type: 'error',
        text: t(
          'audioConfigs.testAudioProviders',
          'Teste disponível para ElevenLabs, Noiz.ai, AWS Polly e Kokoro.',
        ),
      })
      return
    }
    setTestingAudio(true)
    setMessage(null)
    try {
      const payload: {
        provider_id: string
        credentials: Record<string, unknown>
        voice_id: string
        model_id?: string
        voice_settings?: Record<string, unknown>
      } = {
        provider_id: providerId,
        credentials: credsObj,
        voice_id:
          providerId === 'aws_polly'
            ? (voiceId.trim() || 'Camila')
            : providerId === 'kokoro'
              ? (voiceId.trim() || 'pf_dora')
              : (voiceId.trim() || 'default'),
        model_id: modelId,
      }
      if (providerId === 'aws_polly' && voiceSettings.engine) {
        payload.voice_settings = { engine: voiceSettings.engine }
      }
      if (providerId === 'kokoro') {
        payload.voice_settings = {
          lang_code: (voiceSettings.lang_code as string) || 'p',
          speed: parseFloat(String(voiceSettings.speed ?? '1')) || 1,
        }
      }
      const res = await testAudioGeneration(payload)
      const blobUrl = await fetchAudioAsBlobUrl(res.download_url)
      const audio = new Audio(blobUrl)
      audio.onended = () => URL.revokeObjectURL(blobUrl)
      await audio.play()
      setMessage({ type: 'success', text: t('audioConfigs.testAudioSuccess', 'Áudio de teste reproduzido.') })
    } catch (e: unknown) {
      setMessage({ type: 'error', text: e instanceof Error ? e.message : String(e) })
    } finally {
      setTestingAudio(false)
    }
  }

  const handleAddConfig = async () => {
    try {
      setMessage(null)
      const creds: Record<string, string> = {}
      getCredsForProvider(newConfig.provider_id).forEach(({ key }) => {
        const v = newConfig.credentials[key]
        if (v !== undefined && v !== '') creds[key] = v
      })
      if (newConfig.provider_id === 'elevenlabs' || newConfig.provider_id === 'noiz_ai') {
        if (!creds.api_key?.trim()) {
          setMessage({ type: 'error', text: t('audioConfigs.apiKeyRequired', 'API Key é obrigatória') })
          return
        }
      }
      if (newConfig.provider_id === 'aws_polly') {
        if (!creds.access_key?.trim() || !creds.secret_key?.trim()) {
          setMessage({ type: 'error', text: t('audioConfigs.awsCredsRequired', 'Access Key e Secret Key são obrigatórios') })
          return
        }
      }
      const voiceSettings: Record<string, unknown> = { ...newConfig.voice_settings }
      let voiceId = newConfig.voice_id
      if (newConfig.provider_id === 'elevenlabs') {
        if (newConfig.model_id) voiceSettings.model_id = newConfig.model_id
        if (!voiceId?.trim()) {
          setMessage({ type: 'error', text: t('audioConfigs.voiceIdRequired', 'Voice ID é obrigatório para ElevenLabs') })
          return
        }
      }
      if (newConfig.provider_id === 'aws_polly' && newConfig.voice_settings?.engine) {
        voiceSettings.engine = newConfig.voice_settings.engine
      }
      if (newConfig.provider_id === 'kokoro') {
        if (!voiceId?.trim()) {
          setMessage({ type: 'error', text: t('audioConfigs.kokoroVoiceRequired', 'Nome da voz Kokoro é obrigatório') })
          return
        }
        voiceSettings.lang_code = (newConfig.voice_settings?.lang_code as string) || 'p'
        voiceSettings.speed = parseFloat(String(newConfig.voice_settings?.speed ?? '1')) || 1
      }
      await createAudioConfig({
        provider_id: newConfig.provider_id,
        display_name: newConfig.display_name || undefined,
        credentials: creds,
        voice_id: voiceId || undefined,
        voice_settings: Object.keys(voiceSettings).length ? voiceSettings : undefined,
      })
      setMessage({ type: 'success', text: t('audioConfigs.saveSuccess', 'Configuração salva com sucesso!') })
      setShowAddForm(false)
      setNewConfig({ provider_id: '', display_name: '', credentials: {}, voice_id: '', model_id: '', voice_settings: {} })
      fetchData()
    } catch (e: unknown) {
      setMessage({ type: 'error', text: e instanceof Error ? e.message : String(e) })
    }
  }

  const handleEditConfig = async (config: AudioConfig) => {
    setEditingConfig(config)
    try {
      const withCreds = await getAudioConfigCredentials(config.id)
      const vs = (withCreds.voice_settings || {}) as Record<string, string>
      const creds = (withCreds.credentials || {}) as Record<string, string>
      setEditConfig({
        display_name: withCreds.display_name,
        credentials: creds,
        voice_id: (withCreds.voice_id as string) || '',
        model_id: (vs.model_id as string) || '',
        voice_settings: vs,
      })
      setShowEditForm(true)
    } catch {
      setMessage({ type: 'error', text: t('audioConfigs.loadCredsError', 'Erro ao carregar credenciais') })
      return
    }
  }

  const handleUpdateConfig = async () => {
    if (!editingConfig) return
    try {
      setMessage(null)
      const creds: Record<string, unknown> = {}
      getCredsForProvider(editingConfig.provider_id).forEach(({ key }) => {
        const v = editConfig.credentials[key]
        if (v !== undefined && v !== '') creds[key] = v
      })
      const voiceSettings: Record<string, unknown> = { ...editConfig.voice_settings }
      if (editingConfig.provider_id === 'elevenlabs' && editConfig.model_id) {
        voiceSettings.model_id = editConfig.model_id
      }
      if (editingConfig.provider_id === 'kokoro') {
        voiceSettings.lang_code = (editConfig.voice_settings?.lang_code as string) || 'p'
        voiceSettings.speed = parseFloat(String(editConfig.voice_settings?.speed ?? '1')) || 1
      }
      await updateAudioConfig(editingConfig.id, {
        display_name: editConfig.display_name || undefined,
        credentials: Object.keys(creds).length ? creds : undefined,
        voice_id: editConfig.voice_id || undefined,
        voice_settings: Object.keys(voiceSettings).length ? voiceSettings : undefined,
      })
      setMessage({ type: 'success', text: t('audioConfigs.updateSuccess', 'Configuração atualizada!') })
      setShowEditForm(false)
      setEditingConfig(null)
      fetchData()
    } catch (e: unknown) {
      setMessage({ type: 'error', text: e instanceof Error ? e.message : String(e) })
    }
  }

  const handleDeleteConfig = (configId: string) => {
    setConfigToDelete(configId)
    setDeleteModalOpen(true)
  }

  const confirmDeleteConfig = async () => {
    if (!configToDelete) return
    try {
      setDeleteLoading(true)
      setMessage(null)
      await deleteAudioConfig(configToDelete)
      setMessage({ type: 'success', text: t('audioConfigs.deleteSuccess', 'Config excluída!') })
      setDeleteModalOpen(false)
      setConfigToDelete(null)
      fetchData()
    } catch (e: unknown) {
      setMessage({ type: 'error', text: e instanceof Error ? e.message : String(e) })
    } finally {
      setDeleteLoading(false)
    }
  }

  const handleSetPrimary = async (configId: string) => {
    if (settingPrimary) return
    setSettingPrimary(configId)
    try {
      await setPrimaryAudioConfig(configId)
      setConfigs((prev) =>
        prev.map((c) => ({ ...c, is_primary: c.id === configId }))
      )
    } catch (e: unknown) {
      setMessage({ type: 'error', text: e instanceof Error ? e.message : String(e) })
    } finally {
      setSettingPrimary(null)
    }
  }

  const handleToggleConfig = async (configId: string) => {
    if (togglingConfig) return
    setTogglingConfig(configId)
    try {
      const res = await toggleAudioConfig(configId)
      setConfigs((prev) =>
        prev.map((c) => (c.id === configId ? { ...c, is_enabled: res.is_enabled } : c))
      )
    } catch (e: unknown) {
      setMessage({ type: 'error', text: e instanceof Error ? e.message : String(e) })
    } finally {
      setTogglingConfig(null)
    }
  }

  const providerName = (id: string) => providers.find((p) => p.id === id)?.name || id

  const handleCloneConfig = async (config: AudioConfig) => {
    setCloningConfigId(config.id)
    setMessage(null)
    try {
      const withCreds = await getAudioConfigCredentials(config.id)
      const vs = (withCreds.voice_settings || {}) as Record<string, string>
      const creds = { ...((withCreds.credentials || {}) as Record<string, string>) }
      const baseName = (withCreds.display_name || providerName(config.provider_id)).trim()
      const suffix = t('settings.cloneConfigSuffix', ' (cópia)')
      setShowEditForm(false)
      setEditingConfig(null)
      setShowAddForm(true)
      setNewConfig({
        provider_id: config.provider_id,
        display_name: `${baseName}${suffix}`.slice(0, 200),
        credentials: creds,
        voice_id: (withCreds.voice_id as string) || '',
        model_id: (vs.model_id as string) || '',
        voice_settings: { ...vs },
      })
      setMessage({
        type: 'success',
        text: t(
          'audioConfigs.cloneHint',
          'Cópia carregada: ajuste o nome ou o modelo e salve como nova configuração.'
        ),
      })
      setTimeout(() => {
        document.getElementById('audio-add-config-panel')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }, 0)
    } catch {
      setMessage({ type: 'error', text: t('audioConfigs.loadCredsError', 'Erro ao carregar credenciais') })
    } finally {
      setCloningConfigId(null)
    }
  }

  if (loading) {
    return (
      <div className="flex flex-col gap-6">
        <div className="card-neon flex flex-col items-center justify-center rounded-xl border bg-surface-raised py-16">
          <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
          <p className="mt-3 text-sm text-foreground-subtle">
            {t('audioConfigs.loading', 'Carregando configurações...')}
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-6">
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

      {showAddForm && (
        <div id="audio-add-config-panel">
        <SettingsSection
          title={t('audioConfigs.newConfigTitle', 'Nova configuração de áudio')}
          description={t(
            'audioConfigs.newConfigDesc',
            'Adicione credenciais para TTS: ElevenLabs, AWS Polly, Noiz.ai (API) ou Kokoro (local, sem chave).',
          )}
        >
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs font-medium text-foreground-subtle">
                  {t('audioConfigs.providerLabel', 'Provedor')}
                </Label>
                <select
                  value={newConfig.provider_id}
                  onChange={(e) => {
                    const id = e.target.value
                    setNewConfig((prev) => ({
                      ...prev,
                      provider_id: id,
                      credentials: {},
                      voice_id: id === 'kokoro' ? 'pf_dora' : '',
                      voice_settings:
                        id === 'kokoro'
                          ? { lang_code: 'p', speed: '1' }
                          : ({} as Record<string, string>),
                    }))
                  }}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">{t('audioConfigs.selectProvider', 'Selecione')}</option>
                  {providers.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs font-medium text-foreground-subtle">
                  {t('audioConfigs.displayNameLabel', 'Nome (opcional)')}
                </Label>
                <Input
                  placeholder={t('audioConfigs.displayNamePlaceholder', 'Ex: Conta Free 1')}
                  value={newConfig.display_name}
                  onChange={(e) => setNewConfig((prev) => ({ ...prev, display_name: e.target.value }))}
                />
              </div>
            </div>
            {newConfig.provider_id &&
              getCredsForProvider(newConfig.provider_id).map(({ label, key, type }) => (
                <div key={key} className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">{label}</Label>
                  <div className="relative">
                    <Input
                      type={showCreds ? 'text' : (type || 'text')}
                      placeholder={label}
                      value={newConfig.credentials[key] || ''}
                      onChange={(e) =>
                        setNewConfig((prev) => ({
                          ...prev,
                          credentials: { ...prev.credentials, [key]: e.target.value },
                        }))
                      }
                      className="w-full pr-10"
                    />
                    {(type === 'password' || key.includes('key')) && (
                      <button
                        type="button"
                        onClick={() => setShowCreds(!showCreds)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                      >
                        {showCreds ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            {newConfig.provider_id === 'elevenlabs' && (
              <>
              <p className="text-xs text-muted-foreground">
                {t('audioConfigs.elevenFreeHint', 'Plano free: 10k caracteres/mês. Use vozes e modelos marcados ✓ free. Para uso comercial, inclua "Powered by ElevenLabs" na descrição do vídeo.')}
              </p>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.voiceIdLabel', 'Voice ID')}
                  </Label>
                  <Input
                    placeholder={t('audioConfigs.voiceIdPlaceholder', 'Cole o voice_id da sua conta ElevenLabs')}
                    value={newConfig.voice_id}
                    onChange={(e) => setNewConfig((prev) => ({ ...prev, voice_id: e.target.value.trim() }))}
                    className="text-sm"
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.modelLabel', 'Modelo')}
                  </Label>
                  <select
                    value={newConfig.model_id || 'eleven_multilingual_v2'}
                    onChange={(e) => setNewConfig((prev) => ({ ...prev, model_id: e.target.value }))}
                    className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  >
                    {(providers.find((p) => p.id === 'elevenlabs')?.models || []).map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} {m.free && '✓ free'}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              </>
            )}
            {newConfig.provider_id === 'noiz_ai' && (
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs font-medium text-foreground-subtle">
                  {t('audioConfigs.voiceLabel', 'Voz')}
                </Label>
                <select
                  value={newConfig.voice_id || '883b6b7c'}
                  onChange={(e) => setNewConfig((prev) => ({ ...prev, voice_id: e.target.value }))}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  {(providers.find((p) => p.id === 'noiz_ai')?.voices || []).map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
            {newConfig.provider_id === 'aws_polly' && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.voiceLabel', 'Voz')}
                  </Label>
                  <select
                    value={newConfig.voice_id || 'Camila'}
                    onChange={(e) => setNewConfig((prev) => ({ ...prev, voice_id: e.target.value }))}
                    className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  >
                    {(providers.find((p) => p.id === 'aws_polly')?.voices || []).map((v: { id: string; name: string }) => (
                      <option key={v.id} value={v.id}>
                        {v.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.pollyEngine', 'Engine')}
                  </Label>
                  <select
                    value={newConfig.voice_settings?.engine || 'neural'}
                    onChange={(e) =>
                      setNewConfig((prev) => ({
                        ...prev,
                        voice_settings: { ...prev.voice_settings, engine: e.target.value },
                      }))
                    }
                    className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  >
                    {(providers.find((p) => p.id === 'aws_polly')?.engines || []).map((eng: { id: string; name: string }) => (
                      <option key={eng.id} value={eng.id}>
                        {eng.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}
            {newConfig.provider_id === 'kokoro' && (
              <>
                <p className="text-xs text-muted-foreground">
                  {t(
                    'audioConfigs.kokoroHint',
                    'TTS local (CPU por defeito). No servidor, instale espeak-ng. A primeira síntese pode demorar (download de pesos). Escolha o idioma do pipeline e depois a voz (PT-BR, EN-US ou EN-GB conforme o modelo no HF).',
                  )}
                </p>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <div className="flex flex-col gap-1.5">
                    <Label className="text-xs font-medium text-foreground-subtle">
                      {t('audioConfigs.kokoroLangCode', 'Idioma (lang_code)')}
                    </Label>
                    <select
                      value={newConfig.voice_settings?.lang_code || 'p'}
                      onChange={(e) => {
                        const lang = e.target.value
                        setNewConfig((prev) => {
                          const nextVoices = kokoroVoicesForLang(
                            providers.find((p) => p.id === 'kokoro')?.voices,
                            lang,
                          )
                          const allowed = new Set(nextVoices.map((v) => v.id))
                          const nextVoice =
                            prev.voice_id && allowed.has(prev.voice_id)
                              ? prev.voice_id
                              : nextVoices[0]?.id ?? ''
                          return {
                            ...prev,
                            voice_id: nextVoice,
                            voice_settings: { ...prev.voice_settings, lang_code: lang },
                          }
                        })
                      }}
                      className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                    >
                      {KOKORO_LANG_OPTIONS.map((o) => (
                        <option key={o.id} value={o.id}>
                          {o.name} ({o.id})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <Label className="text-xs font-medium text-foreground-subtle">
                      {t('audioConfigs.voiceLabel', 'Voz')}
                    </Label>
                    <select
                      value={
                        kokoroVoicesNew.some((v) => v.id === newConfig.voice_id)
                          ? newConfig.voice_id
                          : kokoroVoicesNew[0]?.id ?? ''
                      }
                      onChange={(e) => setNewConfig((prev) => ({ ...prev, voice_id: e.target.value }))}
                      className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                    >
                      {kokoroVoicesNew.map((v) => (
                        <option key={v.id} value={v.id}>
                          {v.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <Label className="text-xs font-medium text-foreground-subtle">
                      {t('audioConfigs.kokoroSpeed', 'Velocidade')}
                    </Label>
                    <Input
                      type="number"
                      min={0.5}
                      max={2}
                      step={0.1}
                      value={newConfig.voice_settings?.speed ?? '1'}
                      onChange={(e) =>
                        setNewConfig((prev) => ({
                          ...prev,
                          voice_settings: { ...prev.voice_settings, speed: e.target.value },
                        }))
                      }
                      className="text-sm"
                    />
                  </div>
                </div>
              </>
            )}
            <div className="flex flex-wrap gap-2">
              <Button
                onClick={handleAddConfig}
                disabled={
                  !newConfig.provider_id ||
                  (newConfig.provider_id === 'kokoro'
                    ? !newConfig.voice_id?.trim()
                    : !Object.values(newConfig.credentials).some((v) => v?.trim()))
                }
              >
                {t('audioConfigs.save', 'Salvar')}
              </Button>
              {(newConfig.provider_id === 'elevenlabs' || newConfig.provider_id === 'noiz_ai') && (
                <>
                  <Button
                    variant="outline"
                    onClick={handleTestConnection}
                    disabled={testingConnection || testingAudio || !newConfig.credentials?.api_key?.trim()}
                  >
                    {testingConnection ? <Loader2 className="h-4 w-4 animate-spin" /> : <TestTube className="h-4 w-4" />}
                    {t('audioConfigs.testConnection', 'Testar conexão')}
                  </Button>
                  <Button
                    variant="outline"
                    onClick={handleTestAudio}
                    disabled={
                      testingAudio ||
                      testingConnection ||
                      !newConfig.credentials?.api_key?.trim() ||
                      (newConfig.provider_id === 'elevenlabs' && !newConfig.voice_id?.trim())
                    }
                  >
                    {testingAudio ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
                    {t('audioConfigs.testAudio', 'Gerar áudio de teste')}
                  </Button>
                </>
              )}
              {newConfig.provider_id === 'aws_polly' && (
                <Button
                  variant="outline"
                  onClick={handleTestAudio}
                  disabled={
                    testingAudio ||
                    testingConnection ||
                    !newConfig.credentials?.access_key?.trim() ||
                    !newConfig.credentials?.secret_key?.trim()
                  }
                >
                  {testingAudio ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
                  {t('audioConfigs.testAudio', 'Gerar áudio de teste')}
                </Button>
              )}
              {newConfig.provider_id === 'kokoro' && (
                <Button
                  variant="outline"
                  onClick={handleTestAudio}
                  disabled={testingAudio || testingConnection || !newConfig.voice_id?.trim()}
                >
                  {testingAudio ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
                  {t('audioConfigs.testAudio', 'Gerar áudio de teste')}
                </Button>
              )}
              <Button variant="ghost" onClick={() => setShowAddForm(false)}>
                {t('common.cancel', 'Cancelar')}
              </Button>
            </div>
          </div>
        </SettingsSection>
        </div>
      )}

      {showEditForm && editingConfig && (
        <SettingsSection
          title={t('audioConfigs.editConfigTitle', 'Editar configuração')}
          description={t('audioConfigs.editConfigDesc', 'Atualize credenciais e voz')}
        >
          <div className="space-y-4">
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs font-medium text-foreground-subtle">
                {t('audioConfigs.displayNameLabel', 'Nome')}
              </Label>
              <Input
                value={editConfig.display_name}
                onChange={(e) => setEditConfig((prev) => ({ ...prev, display_name: e.target.value }))}
              />
            </div>
            {getCredsForProvider(editingConfig.provider_id).map(({ label, key, type }) => (
              <div key={key} className="flex flex-col gap-1.5">
                <Label className="text-xs font-medium text-foreground-subtle">{label}</Label>
                <div className="relative">
                  <Input
                    type={showEditCreds ? 'text' : (type || 'text')}
                    value={editConfig.credentials[key] || ''}
                    onChange={(e) =>
                      setEditConfig((prev) => ({
                        ...prev,
                        credentials: { ...prev.credentials, [key]: e.target.value },
                      }))
                    }
                    className="w-full pr-10"
                  />
                  {(type === 'password' || key.includes('key')) && (
                    <button
                      type="button"
                      onClick={() => setShowEditCreds(!showEditCreds)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                    >
                      {showEditCreds ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  )}
                </div>
              </div>
            ))}
            {editingConfig.provider_id === 'elevenlabs' && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.voiceIdLabel', 'Voice ID')}
                  </Label>
                  <Input
                    placeholder={t('audioConfigs.voiceIdPlaceholder', 'Cole o voice_id da sua conta ElevenLabs')}
                    value={editConfig.voice_id || ''}
                    onChange={(e) => setEditConfig((prev) => ({ ...prev, voice_id: e.target.value.trim() || '' }))}
                    className="text-sm"
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.modelLabel', 'Modelo')}
                  </Label>
                  <select
                    value={editConfig.model_id || 'eleven_multilingual_v2'}
                    onChange={(e) => setEditConfig((prev) => ({ ...prev, model_id: e.target.value }))}
                    className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  >
                    {(providers.find((p) => p.id === 'elevenlabs')?.models || []).map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} {m.free && '✓ free'}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}
            {editingConfig.provider_id === 'noiz_ai' && (
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs font-medium text-foreground-subtle">
                  {t('audioConfigs.voiceLabel', 'Voz')}
                </Label>
                <select
                  value={editConfig.voice_id || '883b6b7c'}
                  onChange={(e) => setEditConfig((prev) => ({ ...prev, voice_id: e.target.value }))}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  {(providers.find((p) => p.id === 'noiz_ai')?.voices || []).map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
            {editingConfig.provider_id === 'aws_polly' && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.voiceLabel', 'Voz')}
                  </Label>
                  <select
                    value={editConfig.voice_id || 'Camila'}
                    onChange={(e) => setEditConfig((prev) => ({ ...prev, voice_id: e.target.value }))}
                    className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  >
                    {(providers.find((p) => p.id === 'aws_polly')?.voices || []).map((v: { id: string; name: string }) => (
                      <option key={v.id} value={v.id}>
                        {v.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.pollyEngine', 'Engine')}
                  </Label>
                  <select
                    value={editConfig.voice_settings?.engine || 'neural'}
                    onChange={(e) =>
                      setEditConfig((prev) => ({
                        ...prev,
                        voice_settings: { ...prev.voice_settings, engine: e.target.value },
                      }))
                    }
                    className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  >
                    {(providers.find((p) => p.id === 'aws_polly')?.engines || []).map((eng: { id: string; name: string }) => (
                      <option key={eng.id} value={eng.id}>
                        {eng.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}
            {editingConfig.provider_id === 'kokoro' && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.kokoroLangCode', 'Idioma (lang_code)')}
                  </Label>
                  <select
                    value={editConfig.voice_settings?.lang_code || 'p'}
                    onChange={(e) => {
                      const lang = e.target.value
                      setEditConfig((prev) => {
                        const nextVoices = kokoroVoicesForLang(
                          providers.find((p) => p.id === 'kokoro')?.voices,
                          lang,
                        )
                        const allowed = new Set(nextVoices.map((v) => v.id))
                        const nextVoice =
                          prev.voice_id && allowed.has(prev.voice_id)
                            ? prev.voice_id
                            : nextVoices[0]?.id ?? ''
                        return {
                          ...prev,
                          voice_id: nextVoice,
                          voice_settings: { ...prev.voice_settings, lang_code: lang },
                        }
                      })
                    }}
                    className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  >
                    {KOKORO_LANG_OPTIONS.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name} ({o.id})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.voiceLabel', 'Voz')}
                  </Label>
                  <select
                    value={
                      kokoroVoicesEdit.some((v) => v.id === editConfig.voice_id)
                        ? editConfig.voice_id
                        : kokoroVoicesEdit[0]?.id ?? ''
                    }
                    onChange={(e) => setEditConfig((prev) => ({ ...prev, voice_id: e.target.value }))}
                    className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  >
                    {kokoroVoicesEdit.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs font-medium text-foreground-subtle">
                    {t('audioConfigs.kokoroSpeed', 'Velocidade')}
                  </Label>
                  <Input
                    type="number"
                    min={0.5}
                    max={2}
                    step={0.1}
                    value={editConfig.voice_settings?.speed ?? '1'}
                    onChange={(e) =>
                      setEditConfig((prev) => ({
                        ...prev,
                        voice_settings: { ...prev.voice_settings, speed: e.target.value },
                      }))
                    }
                    className="text-sm"
                  />
                </div>
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              <Button onClick={handleUpdateConfig}>{t('audioConfigs.update', 'Atualizar')}</Button>
              {(editingConfig?.provider_id === 'elevenlabs' || editingConfig?.provider_id === 'noiz_ai') && (
                <>
                  <Button
                    variant="outline"
                    onClick={handleTestConnection}
                    disabled={testingConnection || testingAudio || !editConfig.credentials?.api_key?.trim()}
                  >
                    {testingConnection ? <Loader2 className="h-4 w-4 animate-spin" /> : <TestTube className="h-4 w-4" />}
                    {t('audioConfigs.testConnection', 'Testar conexão')}
                  </Button>
                  <Button
                    variant="outline"
                    onClick={handleTestAudio}
                    disabled={
                      testingAudio ||
                      testingConnection ||
                      !editConfig.credentials?.api_key?.trim() ||
                      (editingConfig?.provider_id === 'elevenlabs' && !editConfig.voice_id?.trim())
                    }
                  >
                    {testingAudio ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
                    {t('audioConfigs.testAudio', 'Gerar áudio de teste')}
                  </Button>
                </>
              )}
              {editingConfig?.provider_id === 'aws_polly' && (
                <Button
                  variant="outline"
                  onClick={handleTestAudio}
                  disabled={
                    testingAudio ||
                    testingConnection ||
                    !editConfig.credentials?.access_key?.trim() ||
                    !editConfig.credentials?.secret_key?.trim()
                  }
                >
                  {testingAudio ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
                  {t('audioConfigs.testAudio', 'Gerar áudio de teste')}
                </Button>
              )}
              {editingConfig?.provider_id === 'kokoro' && (
                <Button
                  variant="outline"
                  onClick={handleTestAudio}
                  disabled={testingAudio || testingConnection || !editConfig.voice_id?.trim()}
                >
                  {testingAudio ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
                  {t('audioConfigs.testAudio', 'Gerar áudio de teste')}
                </Button>
              )}
              <Button variant="ghost" onClick={() => setShowEditForm(false)}>
                {t('common.cancel', 'Cancelar')}
              </Button>
            </div>
          </div>
        </SettingsSection>
      )}

      <SettingsSection
        title={t('audioConfigs.listTitle', 'Configurações de áudio')}
        description={t('audioConfigs.listDesc', 'Gerencie múltiplas chaves por provedor. Use a primária no Kit Viral ou escolha qual usar.')}
      >
        <div className="flex flex-col gap-4">
          <Button
            variant="outline"
            size="sm"
            className="w-fit gap-2"
            onClick={() => setShowAddForm(true)}
          >
            <Plus className="h-4 w-4" />
            {t('audioConfigs.addConfig', 'Adicionar configuração')}
          </Button>
          {configs.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {t('audioConfigs.noConfigs', 'Nenhuma configuração. Adicione uma para gerar narrações.')}
            </p>
          ) : (
            <div className="flex flex-col gap-2">
              {configs.map((cfg) => (
                <div
                  key={cfg.id}
                  className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 ${
                    cfg.is_enabled ? 'border-border bg-surface' : 'border-border/50 bg-muted/30 opacity-70'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <Mic className="h-4 w-4 text-muted-foreground" />
                    <span className="font-medium">
                      {cfg.display_name || providerName(cfg.provider_id)}
                    </span>
                    {cfg.is_primary && (
                      <span className="rounded bg-brand/20 px-1.5 py-0.5 text-xs text-brand">
                        {t('audioConfigs.primary', 'Padrão')}
                      </span>
                    )}
                    {!cfg.is_enabled && (
                      <span className="text-xs text-muted-foreground">
                        ({t('audioConfigs.disabled', 'desativado')})
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8"
                      onClick={() => handleSetPrimary(cfg.id)}
                      disabled={cfg.is_primary || settingPrimary === cfg.id}
                      title={t('audioConfigs.setPrimary', 'Definir como padrão')}
                    >
                      {settingPrimary === cfg.id ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Star className={`h-4 w-4 ${cfg.is_primary ? 'fill-brand text-brand' : ''}`} />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8"
                      onClick={() => handleToggleConfig(cfg.id)}
                      disabled={togglingConfig === cfg.id}
                      title={cfg.is_enabled ? t('audioConfigs.disable', 'Desativar') : t('audioConfigs.enable', 'Ativar')}
                    >
                      {togglingConfig === cfg.id ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Power className={`h-4 w-4 ${cfg.is_enabled ? 'text-green-600' : 'text-muted-foreground'}`} />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8"
                      onClick={() => handleEditConfig(cfg)}
                      title={t('common.edit', 'Editar')}
                    >
                      <Edit className="h-4 w-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8"
                      onClick={() => void handleCloneConfig(cfg)}
                      disabled={cloningConfigId === cfg.id}
                      title={t('audioConfigs.cloneConfig', 'Duplicar configuração')}
                      data-testid="clone-audio-config-btn"
                    >
                      {cloningConfigId === cfg.id ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Copy className="h-4 w-4" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8 text-destructive hover:text-destructive"
                      onClick={() => handleDeleteConfig(cfg.id)}
                      title={t('common.delete', 'Excluir')}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </SettingsSection>

      <Dialog open={deleteModalOpen} onOpenChange={setDeleteModalOpen}>
        <DialogContent>
          <p>{t('audioConfigs.deleteConfirm', 'Excluir esta configuração?')}</p>
        </DialogContent>
        <DialogFooter>
          <Button variant="outline" onClick={() => setDeleteModalOpen(false)}>
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            onClick={confirmDeleteConfig}
            disabled={deleteLoading}
          >
            {deleteLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : t('common.delete', 'Excluir')}
          </Button>
        </DialogFooter>
      </Dialog>
    </div>
  )
}