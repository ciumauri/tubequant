'use client'

import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Dialog, DialogHeader, DialogContent, DialogFooter } from '@/components/ui/dialog'
import {
  Plus,
  Trash2,
  TestTube,
  Edit,
  Settings,
  BarChart3,
  CheckCircle,
  XCircle,
  Loader2,
  Key,
  DollarSign,
  Eye,
  EyeOff,
  Power,
  Star,
} from 'lucide-react'
import { getApiBaseUrl } from '@/lib/api/config'
import { getStoredToken } from '@/lib/api/auth'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

interface LLMProvider {
  name: string
  display_name: string
  models: Array<{ name: string; free: boolean }>
  max_tokens: number
  supports_streaming: boolean
  supports_functions: boolean
}

interface LLMConfig {
  id: string
  provider: string
  display_name: string
  /** Nome amigável definido pelo usuário (várias chaves do mesmo provedor). */
  config_name?: string | null
  model: string
  available_models: string[]
  api_key?: string
  custom_settings?: Record<string, any>
  last_used_at?: string
  created_at: string
  is_enabled: boolean
  is_primary: boolean
}

interface UsageStats {
  period_days: number
  total_requests: number
  successful_requests: number
  success_rate: number
  total_tokens: number
  total_cost_usd: string
  avg_response_time_ms: number
  provider_breakdown: Record<string, {
    requests: number
    tokens: number
    cost: number
  }>
}

function SettingsSection({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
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

export function LLMConfigs() {
  useLocale()
  const [providers, setProviders] = useState<LLMProvider[]>([])
  const [configs, setConfigs] = useState<LLMConfig[]>([])
  const [usageStats, setUsageStats] = useState<UsageStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [testing, setTesting] = useState<string | null>(null)
  const [showAddForm, setShowAddForm] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [deleteModalOpen, setDeleteModalOpen] = useState(false)
  const [configToDelete, setConfigToDelete] = useState<string | null>(null)
  const [deleteLoading, setDeleteLoading] = useState(false)
  const [togglingConfig, setTogglingConfig] = useState<string | null>(null)
  const [settingPrimary, setSettingPrimary] = useState<string | null>(null)
  const [editingConfig, setEditingConfig] = useState<LLMConfig | null>(null)
  const [showEditForm, setShowEditForm] = useState(false)
  const [showApiKey, setShowApiKey] = useState(false)
  const [showEditApiKey, setShowEditApiKey] = useState(false)
  const [visibleKeys, setVisibleKeys] = useState<Record<string, boolean>>({})
  const [apiKeys, setApiKeys] = useState<Record<string, string>>({})

  const [newConfig, setNewConfig] = useState({
    provider: '',
    api_key: '',
    model: '',
    config_name: '',
  })

  const [editConfig, setEditConfig] = useState({
    provider: '',
    api_key: '',
    model: '',
    config_name: '',
  })

  useEffect(() => {
    fetchData()
  }, [])

  const fetchData = async () => {
    try {
      setLoading(true)
      
      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`
      
      const [providersRes, configsRes, usageRes] = await Promise.all([
        fetch(`${getApiBaseUrl()}/api/llm/providers`, {
          method: 'GET',
          headers
        }),
        fetch(`${getApiBaseUrl()}/api/starter/llm-configs`, {
          method: 'GET',
          headers
        }),
        fetch(`${getApiBaseUrl()}/api/starter/llm-usage?days=30`, {
          method: 'GET',
          headers
        })
      ])

      if (providersRes.ok) {
        const providersData = await providersRes.json()
        setProviders(providersData)
      }

      if (configsRes.ok) {
        const configsData = await configsRes.json()
        setConfigs(configsData.configs)
      }

      if (usageRes.ok) {
        const usageData = await usageRes.json()
        setUsageStats(usageData.stats)
      }

    } catch (error) {
      setMessage({ type: 'error', text: t('llmGen.configLoadError', 'Erro ao carregar configurações') })
    } finally {
      setLoading(false)
    }
  }

  const handleAddConfig = async () => {
    try {
      setMessage(null)

      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const body: Record<string, string> = {
        provider: newConfig.provider,
        api_key: newConfig.api_key,
        model: newConfig.model,
      }
      if (newConfig.config_name.trim()) {
        body.config_name = newConfig.config_name.trim()
      }

      const response = await fetch(`${getApiBaseUrl()}/api/llm/configs`, {
        method: 'POST',
        headers,
        body: JSON.stringify(body),
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail || t('llmGen.configSaveFail', 'Falha ao salvar configuração'))
      }

      setMessage({ type: 'success', text: t('llmGen.configSaveSuccess', 'Configuração salva com sucesso!') })
      setShowAddForm(false)
      setNewConfig({ provider: '', api_key: '', model: '', config_name: '' })
      fetchData()

    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    }
  }

  const handleTestConnection = async (config: Partial<typeof newConfig>) => {
    try {
      setTesting(config.provider || 'unknown')
      setMessage(null)

      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const response = await fetch(`${getApiBaseUrl()}/api/llm/test-connection`, {
        method: 'POST',
        headers,
        body: JSON.stringify(config),
      })

      const result = await response.json()

      if (result.success) {
        setMessage({ type: 'success', text: t('llmGen.testConnectionOk', 'Conexão OK! Tempo de resposta: {{ms}}ms').replace('{{ms}}', String(result.response_time_ms)) })
      } else {
        setMessage({ type: 'error', text: `Falha no teste: ${result.error}` })
      }

    } catch (error: any) {
      setMessage({ type: 'error', text: t('llmGen.testConnectionFail', 'Falha no teste de conexão: {{message}}').replace('{{message}}', error.message) })
    } finally {
      setTesting(null)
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

      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const response = await fetch(`${getApiBaseUrl()}/api/llm/configs/${configToDelete}`, {
        method: 'DELETE',
        headers,
      })

      if (!response.ok) {
        throw new Error(t('llmGen.configDeleteFail', 'Falha ao excluir configuração'))
      }

      setMessage({ type: 'success', text: t('llmGen.configDeleteSuccess', 'Configuração excluída com sucesso!') })
      setDeleteModalOpen(false)
      setConfigToDelete(null)
      fetchData()

    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setDeleteLoading(false)
    }
  }

  const handleSetPrimary = async (configId: string) => {
    if (settingPrimary) return
    setSettingPrimary(configId)
    try {
      const token = getStoredToken()
      const headers: HeadersInit = {}
      if (token) headers['Authorization'] = `Bearer ${token}`
      const response = await fetch(`${getApiBaseUrl()}/api/llm/configs/${configId}/set-primary`, {
        method: 'PATCH',
        headers,
      })
      if (!response.ok) throw new Error(t('llmGen.setPrimaryFail', 'Falha ao definir provider padrão'))
      setConfigs(prev => prev.map(c => ({ ...c, is_primary: c.id === configId })))
    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setSettingPrimary(null)
    }
  }

  const handleToggleConfig = async (configId: string) => {
    if (togglingConfig) return
    setTogglingConfig(configId)
    try {
      const token = getStoredToken()
      const headers: HeadersInit = {}
      if (token) headers['Authorization'] = `Bearer ${token}`
      const response = await fetch(`${getApiBaseUrl()}/api/llm/configs/${configId}/toggle`, {
        method: 'PATCH',
        headers,
      })
      if (!response.ok) throw new Error(t('llmGen.toggleFail', 'Falha ao alterar status do provider'))
      const { is_enabled } = await response.json()
      setConfigs(prev => prev.map(c => c.id === configId ? { ...c, is_enabled } : c))
    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setTogglingConfig(null)
    }
  }

  const handleEditConfig = async (config: LLMConfig) => {
    setEditingConfig(config)
    setEditConfig({
      provider: config.provider,
      api_key: '',
      model: config.model,
      config_name: config.config_name?.trim() ?? '',
    })
    
    // Buscar a chave atual do backend
    try {
      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const response = await fetch(`${getApiBaseUrl()}/api/llm/configs/${config.id}/key`, {
        method: 'GET',
        headers
      })

      if (response.ok) {
        const data = await response.json()
        setEditConfig((prev) => ({
          ...prev,
          api_key: data.api_key,
          config_name: (data.config_name as string | undefined)?.trim() ?? prev.config_name,
        }))
      }
    } catch (error) {
      console.error('Error fetching API key for edit:', error)
    }
    
    setShowEditForm(true)
  }

  const handleUpdateConfig = async () => {
    if (!editingConfig) return
    try {
      setMessage(null)

      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const patch: Record<string, string> = {
        provider: editConfig.provider,
        model: editConfig.model,
        config_name: editConfig.config_name.trim(),
      }
      if (editConfig.api_key?.trim()) {
        patch.api_key = editConfig.api_key.trim()
      }

      const response = await fetch(`${getApiBaseUrl()}/api/llm/configs/${editingConfig.id}`, {
        method: 'PATCH',
        headers,
        body: JSON.stringify(patch),
      })

      if (!response.ok) {
        throw new Error(t('llmGen.configUpdateFail', 'Falha ao atualizar configuração'))
      }

      setMessage({ type: 'success', text: t('llmGen.configUpdateSuccess', 'Configuração atualizada com sucesso!') })
      setShowEditForm(false)
      setEditingConfig(null)
      fetchData()

    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    }
  }

  const fetchApiKey = async (configId: string) => {
    try {
      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const response = await fetch(`${getApiBaseUrl()}/api/llm/configs/${configId}/key`, {
        method: 'GET',
        headers
      })

      if (!response.ok) {
        throw new Error('Failed to fetch API key')
      }

      const data = await response.json()
      setApiKeys(prev => ({ ...prev, [configId]: data.api_key }))
      
    } catch (error) {
      console.error('Error fetching API key:', error)
      setMessage({ type: 'error', text: t('llmGen.apiKeyError', 'Erro ao obter chave API') })
    }
  }

  const selectedProvider = providers.find(p => p.name === newConfig.provider)
  const selectedEditProvider = providers.find(p => p.name === editConfig.provider)

  if (loading) {
    return (
      <div className="flex flex-col gap-6">
        <div className="card-neon flex flex-col items-center justify-center rounded-xl border bg-surface-raised py-16">
          <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
          <p className="mt-3 text-sm text-foreground-subtle">{t('pages.llm.loadingConfig', 'Carregando configurações...')}</p>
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
        <SettingsSection title={t('pages.llm.newConfigTitle', 'Nova configuração LLM')} description={t('pages.llm.newConfigDesc', 'Adicione um provedor de IA para geração de conteúdo')}>
          <div className="space-y-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="config-name" className="text-xs font-medium text-foreground-subtle">
                {t('pages.llm.configNameLabel', 'Nome desta chave (opcional)')}
              </Label>
              <Input
                id="config-name"
                placeholder={t(
                  'pages.llm.configNamePlaceholder',
                  'Ex.: Gemini trabalho, OpenAI backup — útil com várias chaves do mesmo provedor'
                )}
                value={newConfig.config_name}
                onChange={(e) => setNewConfig((prev) => ({ ...prev, config_name: e.target.value }))}
                maxLength={100}
                className="w-full"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="provider" className="text-xs font-medium text-foreground-subtle">{t('pages.llm.providerLabel', 'Provedor')}</label>
                <select
                  id="provider"
                  value={newConfig.provider}
                  onChange={(e) => setNewConfig(prev => ({ ...prev, provider: e.target.value, model: '' }))}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">{t('pages.llm.selectProvider', 'Selecione um provedor')}</option>
                  {providers.map((provider) => (
                    <option key={provider.name} value={provider.name}>
                      {provider.display_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="model" className="text-xs font-medium text-foreground-subtle">{t('pages.llm.modelLabel', 'Modelo')}</label>
                <select
                  id="model"
                  value={newConfig.model}
                  onChange={(e) => setNewConfig(prev => ({ ...prev, model: e.target.value }))}
                  disabled={!selectedProvider}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">{t('pages.llm.selectModel', 'Selecione um modelo')}</option>
                  {selectedProvider?.models.map((model) => (
                    <option key={model.name} value={model.name}>
                      {model.name}{model.free && t('llmGen.freeBadge', ' (grátis)')}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="api_key" className="text-xs font-medium text-foreground-subtle">{t('pages.llm.apiKeyLabel', 'Chave API')}</Label>
              <div className="relative">
                <Input
                  id="api_key"
                  type={showApiKey ? 'text' : 'password'}
                  placeholder={t('llmGen.apiKeyPlaceholder', 'Sua chave API')}
                  value={newConfig.api_key}
                  onChange={(e) => setNewConfig(prev => ({ ...prev, api_key: e.target.value }))}
                  className="w-full pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowApiKey(!showApiKey)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  aria-label={showApiKey ? t('llmGen.hideKey', 'Ocultar chave') : t('llmGen.showKey', 'Mostrar chave')}
                >
                  {showApiKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {selectedProvider && (
              <div className="grid grid-cols-1 gap-3 rounded-lg border border-border bg-surface/50 p-4 sm:grid-cols-3">
                <div className="text-sm text-foreground-subtle">
                  <span className="font-medium text-foreground">{t('llmGen.maxTokensLabel', 'Máx. tokens:')}</span> {selectedProvider.max_tokens.toLocaleString('pt-BR')}
                </div>
                <div className="text-sm text-foreground-subtle">
                  <span className="font-medium text-foreground">{t('llmGen.streaming', 'Streaming:')}</span>{' '}
                  <span className={selectedProvider.supports_streaming ? 'text-green-600' : 'text-destructive'}>
                    {selectedProvider.supports_streaming ? t('llmGen.yes', 'Sim') : t('llmGen.no', 'Não')}
                  </span>
                </div>
                <div className="text-sm text-foreground-subtle">
                  <span className="font-medium text-foreground">{t('llmGen.functionsLabel', 'Funções:')}</span>{' '}
                  <span className={selectedProvider.supports_functions ? 'text-green-600' : 'text-destructive'}>
                    {selectedProvider.supports_functions ? t('llmGen.yes', 'Sim') : t('llmGen.no', 'Não')}
                  </span>
                </div>
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <Button
                onClick={handleAddConfig}
                disabled={!newConfig.provider || !newConfig.model || !newConfig.api_key}
              >
                {t('llmGen.saveConfig', 'Salvar configuração')}
              </Button>
              <Button
                variant="outline"
                onClick={() => handleTestConnection(newConfig)}
                disabled={!newConfig.provider || !newConfig.model || !newConfig.api_key || testing === newConfig.provider}
              >
                {testing === newConfig.provider ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <TestTube className="mr-2 h-4 w-4" />
                )}
                {t('pages.llm.testConnectionButton', 'Testar conexão')}
              </Button>
              <Button variant="ghost" onClick={() => setShowAddForm(false)}>
                {t('common.cancel', 'Cancelar')}
              </Button>
            </div>
          </div>
        </SettingsSection>
      )}

      {/* Edit Configuration Form */}
      {showEditForm && (
        <SettingsSection title={t('pages.llm.editConfigTitle', 'Editar configuração')} description={t('pages.llm.editConfigDesc', 'Atualize nome, provedor, modelo e chave API')}>
          <div className="space-y-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="edit-config-name" className="text-xs font-medium text-foreground-subtle">
                {t('pages.llm.configNameLabel', 'Nome desta chave (opcional)')}
              </Label>
              <Input
                id="edit-config-name"
                placeholder={t('pages.llm.configNamePlaceholder', 'Ex.: Gemini trabalho')}
                value={editConfig.config_name}
                onChange={(e) => setEditConfig((prev) => ({ ...prev, config_name: e.target.value }))}
                maxLength={100}
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="edit-provider" className="text-xs font-medium text-foreground-subtle">{t('pages.llm.providerLabel', 'Provedor')}</label>
                <select
                  id="edit-provider"
                  value={editConfig.provider}
                  onChange={(e) => setEditConfig(prev => ({ ...prev, provider: e.target.value, model: '' }))}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">{t('pages.llm.selectProvider', 'Selecione um provedor')}</option>
                  {providers.map((provider) => (
                    <option key={provider.name} value={provider.name}>
                      {provider.display_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="edit-model" className="text-xs font-medium text-foreground-subtle">{t('pages.llm.modelLabel', 'Modelo')}</label>
                <select
                  id="edit-model"
                  value={editConfig.model}
                  onChange={(e) => setEditConfig(prev => ({ ...prev, model: e.target.value }))}
                  disabled={!selectedEditProvider}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">{t('pages.llm.selectModel', 'Selecione um modelo')}</option>
                  {selectedEditProvider?.models.map((model) => (
                    <option key={model.name} value={model.name}>
                      {model.name}{model.free && t('llmGen.freeBadge', ' (grátis)')}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="edit-api-key" className="text-xs font-medium text-foreground-subtle">{t('pages.llm.apiKeyLabel', 'Chave API')}</label>
              <div className="relative">
                <input
                  id="edit-api-key"
                  type={showEditApiKey ? 'text' : 'password'}
                  value={editConfig.api_key}
                  onChange={(e) => setEditConfig(prev => ({ ...prev, api_key: e.target.value }))}
                  placeholder={t('llmGen.apiKeyNewPlaceholder', 'Nova chave API (deixe em branco para manter)')}
                  className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 pr-10 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                />
                <button
                  type="button"
                  onClick={() => setShowEditApiKey(!showEditApiKey)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  aria-label={showEditApiKey ? t('llmGen.hideKey', 'Ocultar chave') : t('llmGen.showKey', 'Mostrar chave')}
                >
                  {showEditApiKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button
                onClick={handleUpdateConfig}
                disabled={!editConfig.provider || !editConfig.model}
              >
                {t('llmGen.updateConfig', 'Atualizar configuração')}
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setShowEditForm(false)
                  setEditingConfig(null)
                  setEditConfig({ provider: '', api_key: '', model: '', config_name: '' })
                }}
              >
                {t('common.cancel', 'Cancelar')}
              </Button>
            </div>
          </div>
        </SettingsSection>
      )}

      {!showEditForm && (
        <SettingsSection
          title={t('llmGen.providersLLM', 'Provedores LLM')}
          description={t('pages.llm.providersDesc', 'Provedores de IA para geração de scripts, títulos e ideias. Adicione ou edite configurações.')}
        >
          <div className="flex flex-col gap-4">
            <div className="flex justify-end">
              <Button onClick={() => setShowAddForm(true)} className="gap-2" size="sm">
                <Plus className="h-4 w-4" />
                {t('llmGen.addConfig', 'Adicionar configuração')}
              </Button>
            </div>

            {configs.length === 0 && !showAddForm ? (
              <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-surface/30 py-12 text-center">
                <Key className="mx-auto size-10 text-foreground-subtle" />
                <h3 className="mt-4 text-sm font-medium text-foreground">{t('pages.llm.noConfig', 'Nenhuma configuração')}</h3>
                <p className="mt-1 max-w-sm text-xs text-foreground-subtle">
                  Adicione seu primeiro provedor de IA para usar o gerador de conteúdo.
                </p>
                <Button onClick={() => setShowAddForm(true)} className="mt-4 gap-2" size="sm">
                  <Plus className="h-4 w-4" />
                  {t('llmGen.addConfig', 'Adicionar configuração')}
                </Button>
              </div>
            ) : (
              <div className="grid gap-4">
                {configs.map((config) => (
                  <div
                    key={config.id}
                    className={`flex flex-col gap-3 rounded-xl border p-4 transition-colors ${
                      config.is_enabled !== false
                        ? 'border-border bg-surface/50'
                        : 'border-border/50 bg-surface/20 opacity-60'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <Settings className="size-4 text-foreground-subtle" />
                          <span className="font-medium text-foreground">
                            {config.config_name?.trim()
                              ? config.config_name.trim()
                              : config.display_name}
                          </span>
                          {config.is_primary && (
                            <Badge className="bg-yellow-500/15 text-yellow-500 border-yellow-500/30 text-xs px-1.5 py-0">
                              {t('llmGen.primaryBadge', 'Padrão')}
                            </Badge>
                          )}
                        </div>
                        <p className="mt-0.5 text-xs text-foreground-subtle">
                          {config.config_name?.trim() ? (
                            <>
                              <span className="text-foreground/80">{config.display_name}</span>
                              {' · '}
                            </>
                          ) : null}
                          {t('pages.llm.modelLabel', 'Modelo')}: {config.model}
                          {config.last_used_at &&
                            ` • ${t('llmGen.lastUsed', 'Último uso')}: ${new Date(config.last_used_at).toLocaleDateString()}`}
                        </p>
                      </div>
                      <div className="flex gap-2">
                        {/* Definir como padrão */}
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleSetPrimary(config.id)}
                          disabled={settingPrimary === config.id || config.is_primary}
                          title={config.is_primary
                            ? t('llmGen.alreadyPrimary', 'Já é o provider padrão')
                            : t('llmGen.setAsPrimary', 'Definir como padrão')}
                          className={config.is_primary
                            ? 'text-yellow-500 border-yellow-500/40 cursor-default'
                            : 'text-muted-foreground hover:text-yellow-500 hover:border-yellow-500/40'}
                        >
                          {settingPrimary === config.id ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Star className={`h-4 w-4 ${config.is_primary ? 'fill-yellow-500' : ''}`} />
                          )}
                        </Button>
                        {/* Toggle ativo/inativo */}
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleToggleConfig(config.id)}
                          disabled={togglingConfig === config.id}
                          title={config.is_enabled !== false
                            ? t('llmGen.deactivateProvider', 'Desativar provider')
                            : t('llmGen.activateProvider', 'Ativar provider')}
                          data-testid="toggle-config-btn"
                          className={config.is_enabled !== false
                            ? 'text-green-500 hover:text-green-600 border-green-500/30'
                            : 'text-muted-foreground hover:text-foreground'}
                        >
                          {togglingConfig === config.id ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Power className="h-4 w-4" />
                          )}
                        </Button>
                        <Button variant="outline" size="sm" onClick={() => handleEditConfig(config)} title={t('llmGen.edit', 'Editar')}>
                          <Edit className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() =>
                            handleTestConnection({
                              provider: config.provider,
                              model: config.model,
                              api_key: '***',
                            })
                          }
                          disabled={testing === config.provider || config.is_enabled === false}
                          title={t('llmGen.testConnection', 'Testar conexão')}
                        >
                          {testing === config.provider ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <TestTube className="h-4 w-4" />
                          )}
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleDeleteConfig(config.id)}
                          data-testid="delete-config-btn"
                          title={t('llmGen.delete', 'Excluir')}
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="secondary">{config.provider}</Badge>
                      <Badge
                        variant="outline"
                        className={config.is_enabled !== false
                          ? 'border-green-500/40 text-green-500'
                          : 'border-border text-muted-foreground'}
                      >
                        {config.is_enabled !== false
                          ? t('llmGen.activeBadge', 'Ativo')
                          : t('llmGen.inactiveBadge', 'Inativo')}
                      </Badge>
                      {!config.is_primary && config.is_enabled !== false && (
                        <button
                          onClick={() => handleSetPrimary(config.id)}
                          className="text-xs text-muted-foreground hover:text-yellow-500 underline-offset-2 hover:underline transition-colors"
                          disabled={!!settingPrimary}
                        >
                          {t('llmGen.setAsPrimaryLink', 'Definir como padrão')}
                        </button>
                      )}
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label className="text-xs font-medium text-foreground-subtle">{t('pages.llm.apiKeyLabel', 'Chave API')}</Label>
                      <div className="relative">
                        <Input
                          type={visibleKeys[config.id] ? 'text' : 'password'}
                          value={
                            visibleKeys[config.id] && apiKeys[config.id] ? apiKeys[config.id] : '••••••••••••••••'
                          }
                          readOnly
                          className="w-full pr-10 text-xs"
                        />
                        <button
                          type="button"
                          onClick={() => {
                            setVisibleKeys((prev) => ({ ...prev, [config.id]: !prev[config.id] }))
                            if (!visibleKeys[config.id] && !apiKeys[config.id]) fetchApiKey(config.id)
                          }}
                          className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                          title={t('llmGen.toggleKey', 'Mostrar/ocultar chave')}
                        >
                          {visibleKeys[config.id] ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </SettingsSection>
      )}

      {usageStats && (
        <SettingsSection
          title={t('llmGen.usageAndStats', 'Uso e estatísticas')}
          description={`Últimos ${usageStats?.period_days ?? 30} dias — requisições, tokens e custo por provedor`}
        >
          <div className="flex flex-col gap-6">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div className="rounded-lg border border-border bg-surface/50 p-4">
                <p className="text-xs font-medium text-foreground-subtle">{t('llmGen.totalRequests', 'Total de requisições')}</p>
                <p className="mt-1 text-2xl font-bold text-foreground">
                  {usageStats?.total_requests?.toLocaleString('pt-BR') ?? '0'}
                </p>
                <p className="mt-0.5 text-xs text-foreground-subtle">
                  Últimos {usageStats?.period_days ?? 30} dias
                </p>
              </div>
              <div className="rounded-lg border border-border bg-surface/50 p-4">
                <p className="text-xs font-medium text-foreground-subtle">Taxa de sucesso</p>
                <p className="mt-1 text-2xl font-bold text-foreground">
                  {usageStats?.success_rate?.toFixed(1) ?? '0.0'}%
                </p>
                <p className="mt-0.5 text-xs text-foreground-subtle">
                  {usageStats?.successful_requests ?? 0} com sucesso
                </p>
              </div>
              <div className="rounded-lg border border-border bg-surface/50 p-4">
                <p className="text-xs font-medium text-foreground-subtle">Total de tokens</p>
                <p className="mt-1 text-2xl font-bold text-foreground">
                  {usageStats?.total_tokens?.toLocaleString('pt-BR') ?? '0'}
                </p>
                <p className="mt-0.5 text-xs text-foreground-subtle">{t('llmGen.inputOutput', 'Entrada + saída')}</p>
              </div>
              <div className="rounded-lg border border-border bg-surface/50 p-4">
                <p className="flex items-center gap-1 text-xs font-medium text-foreground-subtle">
                  Custo total
                  <DollarSign className="size-3" />
                </p>
                <p className="mt-1 text-2xl font-bold text-foreground">
                  ${usageStats?.total_cost_usd ?? '0.000000'}
                </p>
                <p className="mt-0.5 text-xs text-foreground-subtle">USD</p>
              </div>
            </div>

            {usageStats?.provider_breakdown && Object.keys(usageStats.provider_breakdown).length > 0 && (
              <div>
                <h4 className="mb-3 text-sm font-semibold text-foreground">Uso por provedor</h4>
                <div className="space-y-3">
                  {Object.entries(usageStats.provider_breakdown).map(([provider, stats]) => (
                    <div
                      key={provider}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface/30 p-3"
                    >
                      <div className="flex items-center gap-2">
                        <Badge variant="outline">{provider}</Badge>
                        <span className="text-sm text-foreground-subtle">
                          {stats.requests} requisições • {stats.tokens.toLocaleString('pt-BR')} tokens
                        </span>
                      </div>
                      <div className="text-right text-sm">
                        <span className="font-semibold text-foreground">${stats.cost.toFixed(6)}</span>
                        <p className="text-xs text-foreground-subtle">
                          Média: ${(stats.cost / stats.requests).toFixed(6)} por requisição
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-lg border border-border bg-surface/30 p-4">
                <Label className="text-xs font-medium text-foreground-subtle">{t('llmGen.avgResponseTime', 'Tempo médio de resposta')}</Label>
                <p className="mt-1 text-xl font-bold text-foreground">
                  {usageStats?.avg_response_time_ms ?? 0} ms
                </p>
              </div>
              <div className="rounded-lg border border-border bg-surface/30 p-4">
                <Label className="text-xs font-medium text-foreground-subtle">{t('llmGen.avgCostPerRequest', 'Custo médio por requisição')}</Label>
                <p className="mt-1 text-xl font-bold text-foreground">
                  {usageStats?.total_requests && usageStats?.total_cost_usd
                    ? (parseFloat(usageStats.total_cost_usd) / usageStats.total_requests).toFixed(6)
                    : '0.000000'}
                </p>
              </div>
            </div>
          </div>
        </SettingsSection>
      )}

      {/* Delete Confirmation Dialog */}
      <Dialog
        open={deleteModalOpen}
        onOpenChange={setDeleteModalOpen}
        title={t('llmGen.deleteConfigTitle', 'Excluir Configuração')}
        description={t('llmGen.deleteConfigConfirm', 'Tem certeza que deseja excluir esta configuração?')}
        preventCloseOnLoading={true}
        loading={deleteLoading}
      >
        <DialogContent>
          <p className="text-sm text-foreground-subtle">
            Esta ação não pode ser desfeita.
          </p>
        </DialogContent>
        
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() => setDeleteModalOpen(false)}
            disabled={deleteLoading}
          >
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            type="button"
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            onClick={confirmDeleteConfig}
            disabled={deleteLoading}
          >
            {deleteLoading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Excluindo...
              </>
            ) : (
              t('llmGen.delete', 'Excluir')
            )}
          </Button>
        </DialogFooter>
      </Dialog>
    </div>
  )
}
