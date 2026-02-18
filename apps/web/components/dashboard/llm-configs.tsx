"use client";

import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { 
  Plus, 
  Trash2, 
  TestTube, 
  Settings, 
  BarChart3, 
  CheckCircle, 
  XCircle,
  Loader2,
  Key,
  Zap,
  DollarSign
} from 'lucide-react';

interface LLMProvider {
  name: string;
  display_name: string;
  models: string[];
  max_tokens: number;
  supports_streaming: boolean;
  supports_functions: boolean;
}

interface LLMConfig {
  id: string;
  provider: string;
  display_name: string;
  model: string;
  available_models: string[];
  custom_settings?: Record<string, any>;
  last_used_at?: string;
  created_at: string;
}

interface UsageStats {
  period_days: number;
  total_requests: number;
  successful_requests: number;
  success_rate: number;
  total_tokens: number;
  total_cost_usd: string;
  avg_response_time_ms: number;
  provider_breakdown: Record<string, {
    requests: number;
    tokens: number;
    cost: number;
  }>;
}

export default function LLMConfigs() {
  const [providers, setProviders] = useState<LLMProvider[]>([]);
  const [configs, setConfigs] = useState<LLMConfig[]>([]);
  const [usageStats, setUsageStats] = useState<UsageStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [testing, setTesting] = useState<string | null>(null);
  const [showAddForm, setShowAddForm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Form state
  const [newConfig, setNewConfig] = useState({
    provider: '',
    api_key: '',
    model: '',
    custom_settings: {}
  });

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      
      // Fetch providers and configs in parallel
      const [providersRes, configsRes, usageRes] = await Promise.all([
        fetch('/api/llm/providers'),
        fetch('/api/starter/llm-configs'),
        fetch('/api/starter/llm-usage?days=30')
      ]);

      if (providersRes.ok) {
        const providersData = await providersRes.json();
        setProviders(providersData);
      }

      if (configsRes.ok) {
        const configsData = await configsRes.json();
        setConfigs(configsData.configs);
      }

      if (usageRes.ok) {
        const usageData = await usageRes.json();
        setUsageStats(usageData.stats);
      }

    } catch (error) {
      setError('Failed to fetch LLM data');
    } finally {
      setLoading(false);
    }
  };

  const handleAddConfig = async () => {
    try {
      setError(null);
      setSuccess(null);

      const response = await fetch('/api/llm/configs', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(newConfig),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to save configuration');
      }

      setSuccess('LLM configuration saved successfully!');
      setShowAddForm(false);
      setNewConfig({ provider: '', api_key: '', model: '', custom_settings: {} });
      fetchData();

    } catch (error: any) {
      setError(error.message);
    }
  };

  const handleTestConnection = async (config: Partial<typeof newConfig>) => {
    try {
      setTesting(config.provider || 'unknown');
      setError(null);

      const response = await fetch('/api/llm/test-connection', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(config),
      });

      const result = await response.json();

      if (result.success) {
        setSuccess(`Connection test successful! Response time: ${result.response_time_ms}ms`);
      } else {
        setError(`Connection test failed: ${result.error}`);
      }

    } catch (error: any) {
      setError(`Connection test failed: ${error.message}`);
    } finally {
      setTesting(null);
    }
  };

  const handleDeleteConfig = async (configId: string) => {
    if (!confirm('Are you sure you want to delete this LLM configuration?')) {
      return;
    }

    try {
      const response = await fetch(`/api/llm/configs/${configId}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error('Failed to delete configuration');
      }

      setSuccess('LLM configuration deleted successfully!');
      fetchData();

    } catch (error: any) {
      setError(error.message);
    }
  };

  const selectedProvider = providers.find(p => p.name === newConfig.provider);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-8 w-8 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">LLM Configurations</h1>
          <p className="text-muted-foreground">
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

      {error && (
        <Alert variant="destructive">
          <XCircle className="h-4 w-4" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {success && (
        <Alert>
          <CheckCircle className="h-4 w-4" />
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      )}

      <Tabs defaultValue="configs" className="space-y-4">
        <TabsList>
          <TabsTrigger value="configs">Configurations</TabsTrigger>
          <TabsTrigger value="usage">Usage Statistics</TabsTrigger>
        </TabsList>

        <TabsContent value="configs" className="space-y-4">
          {showAddForm && (
            <Card>
              <CardHeader>
                <CardTitle>Add New LLM Configuration</CardTitle>
                <CardDescription>
                  Configure a new AI provider for content generation
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="provider">Provider</Label>
                    <Select
                      value={newConfig.provider}
                      onValueChange={(value) => setNewConfig(prev => ({ ...prev, provider: value, model: '' }))}
                    >
                      <SelectTrigger>
                        <SelectValue placeholder="Select a provider" />
                      </SelectTrigger>
                      <SelectContent>
                        {providers.map((provider) => (
                          <SelectItem key={provider.name} value={provider.name}>
                            <div className="flex items-center gap-2">
                              <Key className="h-4 w-4" />
                              {provider.display_name}
                            </div>
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="model">Model</Label>
                    <Select
                      value={newConfig.model}
                      onValueChange={(value) => setNewConfig(prev => ({ ...prev, model: value }))}
                      disabled={!selectedProvider}
                    >
                      <SelectTrigger>
                        <SelectValue placeholder="Select a model" />
                      </SelectTrigger>
                      <SelectContent>
                        {selectedProvider?.models.map((model) => (
                          <SelectItem key={model} value={model}>
                            {model}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="api_key">API Key</Label>
                  <Input
                    id="api_key"
                    type="password"
                    placeholder="Enter your API key"
                    value={newConfig.api_key}
                    onChange={(e) => setNewConfig(prev => ({ ...prev, api_key: e.target.value }))}
                  />
                </div>

                {selectedProvider && (
                  <div className="grid grid-cols-3 gap-4 p-4 bg-muted rounded-lg">
                    <div className="flex items-center gap-2">
                      <Zap className="h-4 w-4 text-blue-500" />
                      <span className="text-sm">Max Tokens: {selectedProvider.max_tokens.toLocaleString()}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      {selectedProvider.supports_streaming ? (
                        <CheckCircle className="h-4 w-4 text-green-500" />
                      ) : (
                        <XCircle className="h-4 w-4 text-red-500" />
                      )}
                      <span className="text-sm">Streaming</span>
                    </div>
                    <div className="flex items-center gap-2">
                      {selectedProvider.supports_functions ? (
                        <CheckCircle className="h-4 w-4 text-green-500" />
                      ) : (
                        <XCircle className="h-4 w-4 text-red-500" />
                      )}
                      <span className="text-sm">Functions</span>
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
              </CardContent>
            </Card>
          )}

          <div className="grid gap-4">
            {configs.map((config) => (
              <Card key={config.id}>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div>
                        <CardTitle className="flex items-center gap-2">
                          <Settings className="h-5 w-5" />
                          {config.display_name}
                        </CardTitle>
                        <CardDescription>
                          Model: {config.model}
                          {config.last_used_at && ` • Last used: ${new Date(config.last_used_at).toLocaleDateString()}`}
                        </CardDescription>
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleTestConnection({
                          provider: config.provider,
                          model: config.model,
                          api_key: '***' // Would need to fetch the actual key for testing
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
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="flex gap-2">
                    <Badge variant="secondary">{config.provider}</Badge>
                    {config.last_used_at && (
                      <Badge variant="outline">Active</Badge>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}

            {configs.length === 0 && !showAddForm && (
              <Card>
                <CardContent className="flex flex-col items-center justify-center py-12">
                  <Key className="h-12 w-12 text-muted-foreground mb-4" />
                  <h3 className="text-lg font-semibold mb-2">No LLM Configurations</h3>
                  <p className="text-muted-foreground text-center mb-4">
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
        </TabsContent>

        <TabsContent value="usage" className="space-y-4">
          {usageStats ? (
            <div className="grid gap-6">
              <div className="grid grid-cols-4 gap-4">
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium">Total Requests</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold">{usageStats.total_requests.toLocaleString()}</div>
                    <p className="text-xs text-muted-foreground">
                      Last {usageStats.period_days} days
                    </p>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium">Success Rate</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold">{usageStats.success_rate.toFixed(1)}%</div>
                    <p className="text-xs text-muted-foreground">
                      {usageStats.successful_requests} successful
                    </p>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium">Total Tokens</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold">{usageStats.total_tokens.toLocaleString()}</div>
                    <p className="text-xs text-muted-foreground">
                      Input + Output
                    </p>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium">Total Cost</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold">${usageStats.total_cost_usd}</div>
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
                    {Object.entries(usageStats.provider_breakdown).map(([provider, stats]) => (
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
                    ))}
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
                      <div className="text-2xl font-bold">{usageStats.avg_response_time_ms}ms</div>
                    </div>
                    <div>
                      <Label>Average Cost per Request</Label>
                      <div className="text-2xl font-bold">
                        ${(parseFloat(usageStats.total_cost_usd) / usageStats.total_requests).toFixed(6)}
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          ) : (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-12">
                <BarChart3 className="h-12 w-12 text-muted-foreground mb-4" />
                <h3 className="text-lg font-semibold mb-2">No Usage Data</h3>
                <p className="text-muted-foreground text-center">
                  Start generating content to see usage statistics here.
                </p>
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
