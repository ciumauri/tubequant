'use client'

import { useState, useEffect } from 'react'
import { searchChannels, getNiches, ChannelResult } from '@/lib/api/discovery'
import { addChannel, analyzeChannel, listChannels } from '@/lib/api/channels'
import { useDiscovery } from '@/contexts/DiscoveryContext'
import { toast } from '@/lib/utils/toast'
import { autoCategorizeChannel } from '@/lib/utils/category-auto'
import { t } from '@/lib/i18n/translate'
import { useLocale } from '@/lib/contexts/locale-context'
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage'

export default function DiscoveryPage() {
  useLocale()
  const [minSubscribers, setMinSubscribers] = useState(10000)

  const {
    state: {
      searchQuery,
      results,
      loading,
      error,
      trackedChannels,
      trackingLoading,
      analysisLoading,
      usingCache,
    },
    setSearchQuery,
    setResults,
    setLoading,
    setError,
    setTrackedChannels,
    addTrackedChannel,
    setTrackingLoading,
    setAnalysisLoading,
    setCache,
    setUsingCache,
    isChannelTracked,
    isCached,
  } = useDiscovery();

  // Carregar canais rastreados ao montar o componente
  useEffect(() => {
    const loadTrackedChannels = async () => {
      try {
        const channels = await listChannels();
        setTrackedChannels(channels);
      } catch (error) {
        console.error('Erro ao carregar canais rastreados:', error);
      }
    };
    loadTrackedChannels();
  }, [setTrackedChannels]);

  // Restaurar última busca de canais
  useEffect(() => {
    const saved = getLastSearch<{ searchQuery?: string; minSubscribers?: number }>('channel_discovery');
    if (saved?.searchQuery) setSearchQuery(saved.searchQuery);
    if (saved?.minSubscribers != null) setMinSubscribers(saved.minSubscribers);
  }, [setSearchQuery]);

  // Verificar se canal já está sendo rastreado
  const isChannelTrackedLocal = (channelId: string) => trackedChannels.has(channelId);

  const handleSearch = async () => {
    if (!searchQuery.trim()) return

    setLastSearch('channel_discovery', {
      searchQuery,
      minSubscribers,
    })

    // Verificar se já temos resultados em cache
    if (isCached(searchQuery, { min_subscribers: minSubscribers })) {
      console.log('Usando resultados em cache para:', searchQuery);
      const { state } = useDiscovery();
      setResults(state.cachedResults);
      setError(null);
      setUsingCache(true);
      return;
    }

    setLoading(true)
    setError(null)
    setUsingCache(false)
    try {
      const data = await searchChannels({
        q: searchQuery,
        min_subscribers: minSubscribers
      })

      // Se retornou array vazio, provavelmente é erro de quota
      if (data.length === 0) {
        setError(t('pages.channelDiscovery.youtubeQuotaError', 'Limite diário da API do YouTube atingido. Tente novamente amanhã ou use termos de busca mais específicos.'));
      } else {
        setResults(data);
        // Salvar no cache
        setCache(searchQuery, { min_subscribers: minSubscribers }, data);
        console.log('Resultados salvos no cache para:', searchQuery);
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

  const handleAnalyzeChannel = async (channel: ChannelResult) => {
    setAnalysisLoading(channel.channel_id);
    try {
      if (!isChannelTracked(channel.channel_id)) {
        try {
          const autoCategory = autoCategorizeChannel(channel.title, channel.description);
          await addChannel(channel.channel_id, autoCategory);
          addTrackedChannel(channel.channel_id);
        } catch (error) {
          const errorMessage = (error as Error).message;
          if (!errorMessage.includes('already exists') && !errorMessage.includes('já existe')) {
            throw error;
          }
        }
      }

      const analysis = await analyzeChannel(channel.channel_id);
      const channelData = analysis.channel;
      let message = `Análise de "${channelData.title}":\n\n`;
      message += `📊 Inscritos: ${channelData.sub_count?.toLocaleString('pt-BR')}\n`;
      message += `👁️ Views totais: ${channelData.view_count?.toLocaleString('pt-BR')}\n`;
      message += `🎥 Vídeos: ${channelData.video_count?.toLocaleString('pt-BR')}\n`;

      if (channelData.views_gained_7d !== null) {
        message += `📈 Views (7 dias): +${channelData.views_gained_7d.toLocaleString('pt-BR')}\n`;
      }
      if (channelData.subscribers_gained_7d !== null) {
        message += `👥 Inscritos (7 dias): +${channelData.subscribers_gained_7d.toLocaleString('pt-BR')}\n`;
      }

      if (channelData.estimated_earnings_min_usd && channelData.estimated_earnings_max_usd) {
        message += `💰 Estimativa de ganhos: $${channelData.estimated_earnings_min_usd.toFixed(0)}-$${channelData.estimated_earnings_max_usd.toFixed(0)}/mês\n`;
      }

      if (analysis.message) {
        message += `\nℹ️ ${analysis.message}`;
      }

      toast.success(message, { duration: 5000 });
    } catch (error) {
      console.error('Erro na análise:', error);
      const errorMessage = (error as Error).message;

      if (errorMessage.includes('não encontrado')) {
        toast.error(t('pages.channelDiscovery.channelNotFound', 'Canal "{{title}}" não encontrado. Tente adicionar o canal ao rastreamento primeiro.').replace('{{title}}', channel.title));
      } else if (errorMessage.includes('Faça login')) {
        toast.error(t('pages.channelDiscovery.needLoginAnalyze', 'Você precisa estar logado para analisar canais. Faça login e tente novamente.'));
      } else if (errorMessage.includes('quota') || errorMessage.includes('exceeded')) {
        toast.warning(t('pages.channelDiscovery.quotaWarningShort', 'Limite diário da API do YouTube atingido. Tente novamente amanhã.'));
      } else if (errorMessage.includes('API key') || errorMessage.includes('não configurada') || errorMessage.includes('Configuração de Dados Híbridos')) {
        toast.error(t('pages.channelDiscovery.apiNotConfigured', 'API do YouTube não configurada'), {
          description: t('pages.channelDiscovery.apiNotConfiguredDesc', 'Configure a API key em Configurações > Configuração de Dados Híbridos para analisar canais.'),
          duration: 6000
        });
      } else {
        toast.error(t('pages.channelDiscovery.analyzeFailed', 'Não foi possível analisar o canal "{{title}}". Verifique sua conexão e tente novamente.').replace('{{title}}', channel.title));
      }
    } finally {
      setAnalysisLoading(null);
    }
  };

  const handleAddToTracking = async (channel: ChannelResult) => {
    if (isChannelTracked(channel.channel_id)) {
      return;
    }

    setTrackingLoading(channel.channel_id);
    try {
      const autoCategory = autoCategorizeChannel(channel.title, channel.description);
      await addChannel(channel.channel_id, autoCategory);
      addTrackedChannel(channel.channel_id);

      toast.success(`Canal "${channel.title}" adicionado ao rastreamento!`, {
        description: autoCategory
          ? t('pages.channelDiscovery.addSuccessWithNiche', 'Nicho detectado automaticamente: {{category}}. Agora você pode: Ver as métricas na página "Rastreador de Canais" • Analisar o desempenho detalhado').replace('{{category}}', autoCategory)
          : t('pages.channelDiscovery.addSuccessShort', 'Agora você pode: Ver as métricas na página "Rastreador de Canais" • Analisar o desempenho detalhado'),
        duration: 4000
      });
    } catch (error) {
      console.error('Erro ao adicionar canal:', error);
      const errorMessage = (error as Error).message;

      if (errorMessage.includes('already exists') || errorMessage.includes('já existe')) {
        addTrackedChannel(channel.channel_id);
        toast.info(t('pages.channelDiscovery.channelAlreadyTracked', 'Canal "{{title}}" já está sendo rastreado!').replace('{{title}}', channel.title), {
          description: t('pages.channelDiscovery.alreadyTracked', 'Você pode analisar o desempenho clicando em "Analisar Canal"'),
          duration: 4000
        });
      } else if (errorMessage.includes('quota') || errorMessage.includes('exceeded')) {
        toast.warning(t('pages.channelDiscovery.quotaWarningShort', 'Limite diário da API do YouTube atingido. Tente novamente amanhã.'));
      } else if (errorMessage.includes('Faça login')) {
        toast.error(t('pages.channelDiscovery.needLoginAdd', 'Você precisa estar logado para adicionar canais. Faça login e tente novamente.'));
      } else if (errorMessage.includes('API key') || errorMessage.includes('não configurada') || errorMessage.includes('Configuração de Dados Híbridos')) {
        toast.error(t('pages.channelDiscovery.apiNotConfigured', 'API do YouTube não configurada'), {
          description: t('pages.channelDiscovery.apiNotConfiguredDescAdd', 'Configure a API key em Configurações > Configuração de Dados Híbridos para adicionar canais.'),
          duration: 6000
        });
      } else {
        toast.error(t('pages.channelDiscovery.addFailed', 'Não foi possível adicionar o canal "{{title}}". Verifique sua conexão e tente novamente.').replace('{{title}}', channel.title));
      }
    } finally {
      setTrackingLoading(null);
    }
  };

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
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold text-gray-900">
                {t('pages.channelDiscovery.channelsFound', '{{count}} canais encontrados').replace('{{count}}', String(results.length))}
              </h2>
              {usingCache && (
                <div className="flex items-center gap-2 text-sm text-green-600 bg-green-50 px-3 py-1 rounded-full">
                  <div className="h-2 w-2 bg-green-600 rounded-full"></div>
                  {t('pages.channelDiscovery.resultsCached', 'Resultados em cache')}
                </div>
              )}
            </div>
            {results.slice(0, 5).map((channel) => (
              <div key={channel.channel_id} className="bg-white rounded-lg shadow-md p-6">
                <div className="flex gap-4">
                  <img
                    src={channel.thumbnail_url}
                    alt={channel.title}
                    referrerPolicy="no-referrer"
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
                    <div className="mt-4 flex gap-2">
                      <button
                        onClick={() => handleAnalyzeChannel(channel)}
                        disabled={analysisLoading === channel.channel_id || trackingLoading === channel.channel_id}
                        className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
                      >
                        {analysisLoading === channel.channel_id ? (
                          <>
                            <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"></div>
                            Analisando...
                          </>
                        ) : (
                          'Analisar Canal'
                        )}
                      </button>
                      <button
                        onClick={() => handleAddToTracking(channel)}
                        disabled={
                          trackingLoading === channel.channel_id ||
                          analysisLoading === channel.channel_id ||
                          isChannelTracked(channel.channel_id)
                        }
                        className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
                      >
                        {trackingLoading === channel.channel_id ? (
                          <>
                            <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"></div>
                            Adicionando...
                          </>
                        ) : isChannelTracked(channel.channel_id) ? (
                          <>
                            <div className="h-4 w-4">✓</div>
                            Já Rastreado
                          </>
                        ) : (
                          'Adicionar ao Rastreamento'
                        )}
                      </button>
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
                toast.info(`Nichos disponíveis: ${data.length}`);
                console.log('Nichos:', data)
              } catch (error) {
                console.error('Erro:', error)
                toast.error((error as Error).message || 'Erro na API');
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
