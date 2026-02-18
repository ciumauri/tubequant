"use client";

import React, { useState, useEffect } from 'react';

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

export default function LLMManager() {
  const [providers, setProviders] = useState<LLMProvider[]>([]);
  const [configs, setConfigs] = useState<LLMConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAddForm, setShowAddForm] = useState(false);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const [newConfig, setNewConfig] = useState({
    provider: '',
    api_key: '',
    model: ''
  });

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      
      const [providersRes, configsRes] = await Promise.all([
        fetch('/api/llm/providers'),
        fetch('/api/starter/llm-configs')
      ]);

      if (providersRes.ok) {
        const providersData = await providersRes.json();
        setProviders(providersData);
      }

      if (configsRes.ok) {
        const configsData = await configsRes.json();
        setConfigs(configsData.configs);
      }

    } catch (error) {
      setMessage({ type: 'error', text: 'Failed to fetch data' });
    } finally {
      setLoading(false);
    }
  };

  const handleAddConfig = async () => {
    try {
      setMessage(null);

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

      setMessage({ type: 'success', text: 'LLM configuration saved successfully!' });
      setShowAddForm(false);
      setNewConfig({ provider: '', api_key: '', model: '' });
      fetchData();

    } catch (error: any) {
      setMessage({ type: 'error', text: error.message });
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

      setMessage({ type: 'success', text: 'Configuration deleted successfully!' });
      fetchData();

    } catch (error: any) {
      setMessage({ type: 'error', text: error.message });
    }
  };

  const selectedProvider = providers.find(p => p.name === newConfig.provider);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">LLM Configurations</h1>
          <p className="text-gray-600 mt-1">
            Manage your AI model configurations for content generation
          </p>
        </div>
        <button
          onClick={() => setShowAddForm(true)}
          className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition-colors"
        >
          + Add Configuration
        </button>
      </div>

      {message && (
        <div className={`p-4 rounded-lg ${
          message.type === 'success' 
            ? 'bg-green-100 border border-green-400 text-green-700' 
            : 'bg-red-100 border border-red-400 text-red-700'
        }`}>
          {message.text}
        </div>
      )}

      {showAddForm && (
        <div className="bg-white border rounded-lg shadow-sm p-6">
          <h2 className="text-xl font-semibold mb-4">Add New LLM Configuration</h2>
          
          <div className="grid grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Provider
              </label>
              <select
                value={newConfig.provider}
                onChange={(e) => setNewConfig(prev => ({ ...prev, provider: e.target.value, model: '' }))}
                className="w-full p-2 border border-gray-300 rounded-md focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="">Select a provider</option>
                {providers.map((provider) => (
                  <option key={provider.name} value={provider.name}>
                    {provider.display_name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Model
              </label>
              <select
                value={newConfig.model}
                onChange={(e) => setNewConfig(prev => ({ ...prev, model: e.target.value }))}
                disabled={!selectedProvider}
                className="w-full p-2 border border-gray-300 rounded-md focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="">Select a model</option>
                {selectedProvider?.models.map((model) => (
                  <option key={model} value={model}>
                    {model}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 mb-2">
              API Key
            </label>
            <input
              type="password"
              placeholder="Enter your API key"
              value={newConfig.api_key}
              onChange={(e) => setNewConfig(prev => ({ ...prev, api_key: e.target.value }))}
              className="w-full p-2 border border-gray-300 rounded-md focus:ring-blue-500 focus:border-blue-500"
            />
          </div>

          {selectedProvider && (
            <div className="grid grid-cols-3 gap-4 p-4 bg-gray-50 rounded-lg mb-4">
              <div className="text-sm">
                <span className="font-medium">Max Tokens:</span> {selectedProvider.max_tokens.toLocaleString()}
              </div>
              <div className="text-sm">
                <span className="font-medium">Streaming:</span> 
                <span className={selectedProvider.supports_streaming ? 'text-green-600' : 'text-red-600'}>
                  {selectedProvider.supports_streaming ? ' ✓' : ' ✗'}
                </span>
              </div>
              <div className="text-sm">
                <span className="font-medium">Functions:</span>
                <span className={selectedProvider.supports_functions ? 'text-green-600' : 'text-red-600'}>
                  {selectedProvider.supports_functions ? ' ✓' : ' ✗'}
                </span>
              </div>
            </div>
          )}

          <div className="flex gap-2">
            <button
              onClick={handleAddConfig}
              disabled={!newConfig.provider || !newConfig.model || !newConfig.api_key}
              className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
            >
              Save Configuration
            </button>
            <button
              onClick={() => setShowAddForm(false)}
              className="bg-gray-200 text-gray-800 px-4 py-2 rounded-md hover:bg-gray-300"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      <div className="space-y-4">
        {configs.map((config) => (
          <div key={config.id} className="bg-white border rounded-lg shadow-sm p-6">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-lg font-semibold text-gray-900">
                  {config.display_name}
                </h3>
                <p className="text-gray-600">
                  Model: {config.model}
                  {config.last_used_at && ` • Last used: ${new Date(config.last_used_at).toLocaleDateString()}`}
                </p>
              </div>
              <div className="flex gap-2">
                <span className="px-2 py-1 bg-blue-100 text-blue-800 text-sm rounded">
                  {config.provider}
                </span>
                {config.last_used_at && (
                  <span className="px-2 py-1 bg-green-100 text-green-800 text-sm rounded">
                    Active
                  </span>
                )}
                <button
                  onClick={() => handleDeleteConfig(config.id)}
                  className="text-red-600 hover:text-red-800 px-2 py-1 text-sm"
                >
                  Delete
                </button>
              </div>
            </div>
          </div>
        ))}

        {configs.length === 0 && !showAddForm && (
          <div className="bg-white border rounded-lg shadow-sm p-12 text-center">
            <div className="text-gray-400 mb-4">
              <svg className="h-12 w-12 mx-auto" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z" />
              </svg>
            </div>
            <h3 className="text-lg font-semibold text-gray-900 mb-2">No LLM Configurations</h3>
            <p className="text-gray-600 mb-4">
              Add your first AI provider configuration to start generating content with different models.
            </p>
            <button
              onClick={() => setShowAddForm(true)}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700"
            >
              + Add Configuration
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
