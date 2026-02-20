'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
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
  Zap,
  DollarSign,
  Eye,
  EyeOff,
  Gift
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { API_BASE_URL } from '@/lib/api/config'
import { getStoredToken } from '@/lib/api/auth'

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
  model: string
  available_models: string[]
  api_key?: string
  custom_settings?: Record<string, any>
  last_used_at?: string
  created_at: string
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
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        {children}
      </CardContent>
    </Card>
  )
}

export function LLMConfigs() {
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
  const [editingConfig, setEditingConfig] = useState<LLMConfig | null>(null)
  const [showEditForm, setShowEditForm] = useState(false)
  const [showApiKey, setShowApiKey] = useState(false)
  const [showEditApiKey, setShowEditApiKey] = useState(false)
  const [visibleKeys, setVisibleKeys] = useState<Record<string, boolean>>({})
  const [apiKeys, setApiKeys] = useState<Record<string, string>>({})

  const [newConfig, setNewConfig] = useState({
    provider: '',
    api_key: '',
    model: ''
  })

  const [editConfig, setEditConfig] = useState({
    provider: '',
    api_key: '',
    model: ''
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
        fetch(`${API_BASE_URL}/api/llm/providers`, {
          method: 'GET',
          headers
        }),
        fetch(`${API_BASE_URL}/api/starter/llm-configs`, {
          method: 'GET',
          headers
        }),
        fetch(`${API_BASE_URL}/api/starter/llm-usage?days=30`, {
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
      setMessage({ type: 'error', text: 'Failed to fetch data' })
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

      const response = await fetch(`${API_BASE_URL}/api/llm/configs`, {
        method: 'POST',
        headers,
        body: JSON.stringify(newConfig),
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail || 'Failed to save configuration')
      }

      setMessage({ type: 'success', text: 'LLM configuration saved successfully!' })
      setShowAddForm(false)
      setNewConfig({ provider: '', api_key: '', model: '' })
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

      const response = await fetch(`${API_BASE_URL}/api/llm/test-connection`, {
        method: 'POST',
        headers,
        body: JSON.stringify(config),
      })

      const result = await response.json()

      if (result.success) {
        setMessage({ type: 'success', text: `Connection test successful! Response time: ${result.response_time_ms}ms` })
      } else {
        setMessage({ type: 'error', text: `Connection test failed: ${result.error}` })
      }

    } catch (error: any) {
      setMessage({ type: 'error', text: `Connection test failed: ${error.message}` })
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

      const response = await fetch(`${API_BASE_URL}/api/llm/configs/${configToDelete}`, {
        method: 'DELETE',
        headers,
      })

      if (!response.ok) {
        throw new Error('Failed to delete configuration')
      }

      setMessage({ type: 'success', text: 'Configuration deleted successfully!' })
      setDeleteModalOpen(false)
      setConfigToDelete(null)
      fetchData()

    } catch (error: any) {
      setMessage({ type: 'error', text: error.message })
    } finally {
      setDeleteLoading(false)
    }
  }

  const handleEditConfig = async (config: LLMConfig) => {
    setEditingConfig(config)
    setEditConfig({
      provider: config.provider,
      api_key: '',
      model: config.model
    })
    
    // Buscar a chave atual do backend
    try {
      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const response = await fetch(`${API_BASE_URL}/api/llm/configs/${config.id}/key`, {
        method: 'GET',
        headers
      })

      if (response.ok) {
        const data = await response.json()
        setEditConfig(prev => ({ ...prev, api_key: data.api_key }))
      }
    } catch (error) {
      console.error('Error fetching API key for edit:', error)
    }
    
    setShowEditForm(true)
  }

  const handleUpdateConfig = async () => {
    try {
      setMessage(null)

      const token = getStoredToken()
      const headers: HeadersInit = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      // Se API key está vazia, não enviamos no payload
      const configToSend = {
        provider: editConfig.provider,
        model: editConfig.model,
        ...(editConfig.api_key && { api_key: editConfig.api_key })
      }

      const response = await fetch(`${API_BASE_URL}/api/llm/configs`, {
        method: 'POST',
        headers,
        body: JSON.stringify(configToSend),
      })

      if (!response.ok) {
        throw new Error('Failed to update configuration')
      }

      setMessage({ type: 'success', text: 'Configuration updated successfully!' })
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

      const response = await fetch(`${API_BASE_URL}/api/llm/configs/${configId}/key`, {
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
      setMessage({ type: 'error', text: 'Failed to fetch API key' })
    }
  }

  const selectedProvider = providers.find(p => p.name === newConfig.provider)
  const selectedEditProvider = providers.find(p => p.name === editConfig.provider)

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-8 w-8 animate-spin" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-foreground md:text-xl">LLM Configurations</h1>
          <p className="text-muted-foreground text-sm">
            Manage your AI model configurations for content generation
          </p>
        </div>
        <Button
          onClick={() => setShowAddForm(true)}
          className="flex items-center gap-2"
        >
          <Plus className="h-4 w-4" />
          Add Configuration
        </Button>
      </div>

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
        <SettingsSection title="Add New LLM Configuration" description="Configure a new AI provider for content generation">
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="provider" className="text-xs font-medium text-foreground-subtle">Provider</label>
                <select
                  id="provider"
                  value={newConfig.provider}
                  onChange={(e) => setNewConfig(prev => ({ ...prev, provider: e.target.value, model: '' }))}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">Select a provider</option>
                  {providers.map((provider) => (
                    <option key={provider.name} value={provider.name}>
                      {provider.display_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="model" className="text-xs font-medium text-foreground-subtle">Model</label>
                <select
                  id="model"
                  value={newConfig.model}
                  onChange={(e) => setNewConfig(prev => ({ ...prev, model: e.target.value }))}
                  disabled={!selectedProvider}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">Select a model</option>
                  {selectedProvider?.models.map((model) => (
                    <option key={model.name} value={model.name}>
                      {model.name}{model.free && " (GRÁTIS)"}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="api_key">API Key</Label>
              <div className="relative">
                <Input
                  id="api_key"
                  type={showApiKey ? "text" : "password"}
                  placeholder="Enter your API key"
                  value={newConfig.api_key}
                  onChange={(e) => setNewConfig(prev => ({ ...prev, api_key: e.target.value }))}
                  className="w-full pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowApiKey(!showApiKey)}
                  className="absolute right-3 top-1/2 transform -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showApiKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {selectedProvider && (
              <div className="grid grid-cols-3 gap-4 p-4 bg-muted rounded-lg">
                <div className="text-sm">
                  <span className="font-medium">Max Tokens:</span> {selectedProvider.max_tokens.toLocaleString()}
                </div>
                <div className="text-sm">
                  <span className="font-medium">Streaming:</span> 
                  <span className={selectedProvider.supports_streaming ? 'text-green-600' : 'text-destructive'}>
                    {selectedProvider.supports_streaming ? ' ✓' : ' ✗'}
                  </span>
                </div>
                <div className="text-sm">
                  <span className="font-medium">Functions:</span>
                  <span className={selectedProvider.supports_functions ? 'text-green-600' : 'text-destructive'}>
                    {selectedProvider.supports_functions ? ' ✓' : ' ✗'}
                  </span>
                </div>
              </div>
            )}

            <div className="flex gap-2">
              <Button
                onClick={handleAddConfig}
                disabled={!newConfig.provider || !newConfig.model || !newConfig.api_key}
              >
                Save Configuration
              </Button>
              <Button
                variant="outline"
                onClick={() => handleTestConnection(newConfig)}
                disabled={!newConfig.provider || !newConfig.model || !newConfig.api_key || testing === newConfig.provider}
              >
                {testing === newConfig.provider ? (
                  <Loader2 className="h-4 w-4 animate-spin mr-2" />
                ) : (
                  <TestTube className="h-4 w-4 mr-2" />
                )}
                Test Connection
              </Button>
              <Button
                variant="ghost"
                onClick={() => setShowAddForm(false)}
              >
                Cancel
              </Button>
            </div>
          </div>
        </SettingsSection>
      )}

      {/* Edit Configuration Form */}
      {showEditForm && (
        <SettingsSection title="Editar Configuração" description="Atualize os dados do provedor">
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="edit-provider" className="text-xs font-medium text-foreground-subtle">Provider</label>
                <select
                  id="edit-provider"
                  value={editConfig.provider}
                  onChange={(e) => setEditConfig(prev => ({ ...prev, provider: e.target.value, model: '' }))}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">Select a provider</option>
                  {providers.map((provider) => (
                    <option key={provider.name} value={provider.name}>
                      {provider.display_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="edit-model" className="text-xs font-medium text-foreground-subtle">Model</label>
                <select
                  id="edit-model"
                  value={editConfig.model}
                  onChange={(e) => setEditConfig(prev => ({ ...prev, model: e.target.value }))}
                  disabled={!selectedEditProvider}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">Select a model</option>
                  {selectedEditProvider?.models.map((model) => (
                    <option key={model.name} value={model.name}>
                      {model.name}{model.free && " (GRÁTIS)"}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="edit-api-key" className="text-xs font-medium text-foreground-subtle">API Key</label>
              <div className="relative">
                <input
                  id="edit-api-key"
                  type={showEditApiKey ? "text" : "password"}
                  value={editConfig.api_key}
                  onChange={(e) => setEditConfig(prev => ({ ...prev, api_key: e.target.value }))}
                  placeholder="Enter new API key"
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring w-full pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowEditApiKey(!showEditApiKey)}
                  className="absolute right-3 top-1/2 transform -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showEditApiKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="flex gap-2">
              <Button
                onClick={handleUpdateConfig}
                disabled={!editConfig.provider || !editConfig.model || !editConfig.api_key}
                className="flex items-center gap-2"
              >
                <Plus className="h-4 w-4" />
                Update Configuration
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setShowEditForm(false)
                  setEditingConfig(null)
                  setEditConfig({ provider: '', api_key: '', model: '' })
                }}
              >
                Cancel
              </Button>
            </div>
          </div>
        </SettingsSection>
      )}

      {!showEditForm && (
        <div className="grid gap-4">
          {configs.map((config) => (
          <Card key={config.id}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="flex items-center gap-3 text-base">
                    <Settings className="h-4 w-4" />
                    {config.display_name}
                  </CardTitle>
                  <CardDescription className="text-sm">
                    Model: {config.model}
                    {config.last_used_at && ` • Last used: ${new Date(config.last_used_at).toLocaleDateString()}`}
                  </CardDescription>
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleEditConfig(config)}
                  >
                    <Edit className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleTestConnection({
                      provider: config.provider,
                      model: config.model,
                      api_key: '***'
                    })}
                    disabled={testing === config.provider}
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
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                <div className="flex gap-2">
                  <Badge variant="secondary">{config.provider}</Badge>
                  {config.last_used_at && (
                    <Badge variant="outline">Active</Badge>
                  )}
                </div>
                
                <div className="space-y-2">
                  <Label className="text-xs font-medium text-foreground-subtle">API Key</Label>
                  <div className="relative">
                    <Input
                      type={visibleKeys[config.id] ? "text" : "password"}
                      value={visibleKeys[config.id] && apiKeys[config.id] ? apiKeys[config.id] : "••••••••••••••••••••••••••••••••"}
                      readOnly
                      className="w-full pr-10 text-xs"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        setVisibleKeys(prev => ({ ...prev, [config.id]: !prev[config.id] }))
                        if (!visibleKeys[config.id] && !apiKeys[config.id]) {
                          fetchApiKey(config.id)
                        }
                      }}
                      className="absolute right-3 top-1/2 transform -translate-y-1/2 text-muted-foreground hover:text-foreground"
                      title="Mostrar/ocultar chave"
                    >
                      {visibleKeys[config.id] ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}

        {configs.length === 0 && !showAddForm && (
          <Card>
            <CardContent className="flex flex-col items-center justify-center py-12">
              <div className="text-muted-foreground mb-4">
                <Key className="h-12 w-12 mx-auto" />
              </div>
              <h3 className="text-lg font-semibold text-foreground mb-2">No LLM Configurations</h3>
              <p className="text-muted-foreground text-center mb-4 text-sm">
                Add your first AI provider configuration to start generating content with different models.
              </p>
              <Button onClick={() => setShowAddForm(true)}>
                <Plus className="h-4 w-4 mr-2" />
                Add Configuration
              </Button>
            </CardContent>
          </Card>
        )}
        </div>
      )}

      {usageStats && (
        <div className="mt-8">
          <h2 className="text-xl font-semibold mb-6 flex items-center gap-2">
            <BarChart3 className="h-5 w-5" />
            Usage Statistics
          </h2>
          
          <div className="grid grid-cols-4 gap-4 mb-6">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium">Total Requests</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">
                  {usageStats?.total_requests?.toLocaleString() || '0'}
                </div>
                <p className="text-xs text-muted-foreground">
                  Last {usageStats?.period_days || 30} days
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium">Success Rate</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">
                  {usageStats?.success_rate?.toFixed(1) || '0.0'}%
                </div>
                <p className="text-xs text-muted-foreground">
                  {usageStats?.successful_requests || 0} successful
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium">Total Tokens</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">
                  {usageStats?.total_tokens?.toLocaleString() || '0'}
                </div>
                <p className="text-xs text-muted-foreground">
                  Input + Output
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium flex items-center gap-1">
                  Total Cost
                  <DollarSign className="h-3 w-3" />
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">${usageStats?.total_cost_usd || '0.000000'}</div>
                <p className="text-xs text-muted-foreground">
                  <DollarSign className="h-3 w-3 inline" />
                  USD
                </p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Usage by Provider</CardTitle>
              <CardDescription>
                Breakdown of usage across different AI providers
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {usageStats?.provider_breakdown && Object.keys(usageStats.provider_breakdown).length > 0 ? (
                  Object.entries(usageStats.provider_breakdown).map(([provider, stats]) => (
                  <div key={provider} className="flex items-center justify-between p-3 border rounded-lg">
                    <div className="flex items-center gap-3">
                      <Badge variant="outline">{provider}</Badge>
                      <span className="text-sm">
                        {stats.requests} requests • {stats.tokens.toLocaleString()} tokens
                      </span>
                    </div>
                    <div className="text-right">
                      <div className="font-semibold">${stats.cost.toFixed(6)}</div>
                      <div className="text-xs text-muted-foreground">
                        Avg: ${(stats.cost / stats.requests).toFixed(6)} per request
                      </div>
                    </div>
                  </div>
                ))
                ) : (
                  <div className="text-center py-8 text-muted-foreground">
                    No usage data available yet
                  </div>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Performance Metrics</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label>Average Response Time</Label>
                  <div className="text-2xl font-bold">{usageStats?.avg_response_time_ms || 0}ms</div>
                </div>
                <div>
                  <Label>Average Cost per Request</Label>
                  <div className="text-2xl font-bold">
                    {usageStats?.total_requests && usageStats?.total_cost_usd 
                      ? (parseFloat(usageStats.total_cost_usd) / usageStats.total_requests).toFixed(6)
                      : '0.000000'
                    }
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Delete Confirmation Dialog */}
      <Dialog
        open={deleteModalOpen}
        onOpenChange={setDeleteModalOpen}
        title="Excluir Configuração"
        description="Tem certeza que deseja excluir esta configuração?"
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
            Cancelar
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
              'Excluir'
            )}
          </Button>
        </DialogFooter>
      </Dialog>
    </div>
  )
}
