'use client'

import { useState } from 'react'
import { searchChannels, getNiches, ChannelResult } from '@/lib/api/discovery'

export default function DiscoveryPage() {
  const [searchQuery, setSearchQuery] = useState('')
  const [results, setResults] = useState<ChannelResult[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSearch = async () => {
    if (!searchQuery.trim()) return
    
    setLoading(true)
    setError(null)
    try {
      const data = await searchChannels({
        q: searchQuery,
        min_subscribers: 10000
      })
      
      // Se retornou array vazio, provavelmente é erro de quota
      if (data.length === 0) {
        setError('Limite diário da API do YouTube atingido. Tente novamente amanhã ou use termos de busca mais específicos.');
      } else {
        setResults(data);
      }
    } catch (error) {
      console.error('Erro:', error)
      setError((error as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const formatNumber = (num: number) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`
    return num.toString()
  }

  return (
    <div className="min-h-screen bg-gray-50 p-8">
      <div className="max-w-6xl mx-auto">
        <h1 className="text-3xl font-bold text-gray-900 mb-8">
          🔍 Descoberta de Canais YouTube
        </h1>

        <div className="bg-white rounded-lg shadow-md p-6 mb-8">
          <div className="flex gap-4">
            <input
              type="text"
              placeholder="Ex: tecnologia, gaming, musica..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
              className="flex-1 p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            />
            <button
              onClick={handleSearch}
              disabled={loading}
              className="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? 'Buscando...' : 'Buscar'}
            </button>
          </div>
        </div>

        {/* Error Message */}
        {error && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-8">
            <div className="flex items-start gap-3">
              <div className="text-red-500">
                <svg className="h-5 w-5" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
                </svg>
              </div>
              <div className="flex-1">
                <h3 className="text-sm font-medium text-red-800">Erro na busca</h3>
                <p className="mt-1 text-sm text-red-700">{error}</p>
              </div>
              <button
                onClick={() => setError(null)}
                className="text-red-500 hover:text-red-700"
              >
                <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
                </svg>
              </button>
            </div>
          </div>
        )}

        {results.length > 0 && (
          <div className="space-y-4">
            <h2 className="text-xl font-semibold text-gray-900">
              {results.length} canais encontrados
            </h2>
            {results.slice(0, 5).map((channel) => (
              <div key={channel.channel_id} className="bg-white rounded-lg shadow-md p-6">
                <div className="flex gap-4">
                  <img
                    src={channel.thumbnail_url}
                    alt={channel.title}
                    className="h-16 w-16 rounded-lg object-cover"
                    onError={(e) => {
                      e.currentTarget.src = 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="64" height="64"%3E%3Crect width="64" height="64" fill="%23ddd"/%3E%3Ctext x="50%25" y="50%25" text-anchor="middle" dy=".3em"%3ENo Img%3C/text%3E%3C/svg%3E'
                    }}
                  />
                  <div className="flex-1">
                    <h3 className="font-semibold text-gray-900 text-lg">{channel.title}</h3>
                    <p className="text-gray-600 mt-1">{channel.description?.slice(0, 100)}...</p>
                    <div className="mt-3 flex gap-6 text-sm text-gray-600">
                      <span>👥 {formatNumber(channel.subscriber_count)} inscritos</span>
                      <span>👁️ {formatNumber(channel.avg_views_per_video)} views/vídeo</span>
                      <span>🌍 {channel.country}</span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">
            ✅ API Funcionando!
          </h2>
          <button
            onClick={async () => {
              try {
                const data = await getNiches()
                alert(`Nichos disponíveis: ${data.length}`)
                console.log('Nichos:', data)
              } catch (error) {
                console.error('Erro:', error)
                alert((error as Error).message || 'Erro na API')
              }
            }}
            className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700"
          >
            Testar API Nichos
          </button>
        </div>
      </div>
    </div>
  )
}
