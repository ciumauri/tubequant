'use client';

import { useState, useEffect } from 'react';
import { Search, TrendingUp, Globe, BarChart3, Users, Eye, ExternalLink } from 'lucide-react';

const YOUTUBE_CHANNEL = 'https://www.youtube.com/channel/';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { searchChannels, getRecommendations } from '@/lib/api/discovery';
import { getNiches, getSubnichesByNicheId, type NicheWithScore, type SubnicheWithScore } from '@/lib/api/starter';
import { addChannel, analyzeChannel, listChannels } from '@/lib/api/channels';
import { useDiscovery } from '@/contexts/DiscoveryContext';
import { toast } from '@/lib/utils/toast';
import { autoCategorizeChannel } from '@/lib/utils/category-auto';
import { translateNicheName } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage';
interface ChannelResult {
  channel_id: string;
  title: string;
  description: string;
  thumbnail_url: string;
  subscriber_count: number;
  video_count: number;
  avg_views_per_video: number;
  country: string;
  published_at: string;
  total_views?: number;
  engagement_rate?: number;
  recommendation_score?: number;
}

/** Nicho do banco com subnichos carregados (para aba Nichos). */
interface NicheWithSubniches {
  niche: NicheWithScore;
  subniches: SubnicheWithScore[];
}

export function ChannelDiscovery() {
  useLocale();
  const [selectedNiche, setSelectedNiche] = useState('');
  const [minSubscribers, setMinSubscribers] = useState(10000);
  const [maxSubscribers, setMaxSubscribers] = useState('');
  const [activeTab, setActiveTab] = useState<'search' | 'niches'>('search');

  const {
    state,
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
    clearCache,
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

  // Restaurar última busca de canais (aba Buscar)
  useEffect(() => {
    const saved = getLastSearch<{ searchQuery?: string; minSubscribers?: number; maxSubscribers?: string }>('channel_discovery');
    if (saved?.searchQuery) setSearchQuery(saved.searchQuery);
    if (saved?.minSubscribers != null) setMinSubscribers(saved.minSubscribers);
    if (saved?.maxSubscribers !== undefined) setMaxSubscribers(saved.maxSubscribers ?? '');
  }, [setSearchQuery]);

  // Efeito para limpar cache quando filtros mudam
  useEffect(() => {
    clearCache();
  }, [minSubscribers, maxSubscribers, clearCache]);

  const [nichesFromDb, setNichesFromDb] = useState<NicheWithSubniches[]>([]);
  const [nichesLoading, setNichesLoading] = useState(false);
  const [customNicheInput, setCustomNicheInput] = useState('');

  useEffect(() => {
    if (activeTab !== 'niches') return;
    let cancelled = false;
    setNichesLoading(true);
    getNiches({ limit: 80, sort_by: 'score', order: 'desc' })
      .then(async (res) => {
        if (cancelled || !res.niches?.length) {
          setNichesFromDb([]);
          return;
        }
        const niches = res.niches.slice(0, 30);
        const withSubniches = await Promise.all(
          niches.map(async (n) => {
            const id = typeof n.id === 'string' ? parseInt(n.id, 10) : n.id;
            if (Number.isNaN(id)) return { niche: n, subniches: [] as SubnicheWithScore[] };
            try {
              const sub = await getSubnichesByNicheId(id, { limit: 20 });
              return { niche: n, subniches: sub.subniches || [] };
            } catch {
              return { niche: n, subniches: [] as SubnicheWithScore[] };
            }
          })
        );
        if (!cancelled) setNichesFromDb(withSubniches);
      })
      .catch(() => {
        if (!cancelled) setNichesFromDb([]);
      })
      .finally(() => {
        if (!cancelled) setNichesLoading(false);
      });
    return () => { cancelled = true; };
  }, [activeTab]);

  const handleSearch = async () => {
    if (!state.searchQuery.trim()) return;

    setLastSearch('channel_discovery', {
      searchQuery: state.searchQuery,
      minSubscribers,
      maxSubscribers: maxSubscribers ?? '',
    });

    const searchParams = {
      q: state.searchQuery,
      min_subscribers: minSubscribers,
      country: 'BR',
      max_results: 50,
      ...(maxSubscribers && { max_subscribers: Number(maxSubscribers) })
    };

    // Verificar se já temos resultados em cache
    if (isCached(state.searchQuery, searchParams)) {
      console.log('Usando resultados em cache para:', state.searchQuery);
      // Obter resultados do cache do context
      setResults(state.cachedResults);
      setError(null);
      setUsingCache(true);
      return;
    }

    setLoading(true);
    setError(null);
    setUsingCache(false);
    try {
      const data = await searchChannels(searchParams);

      // Se retornou array vazio, provavelmente é erro de quota
      if (data.length === 0) {
        setError(t('pages.channelDiscovery.youtubeQuotaError', 'Limite diário da API do YouTube atingido. Tente novamente amanhã ou use termos de busca mais específicos.'));
      } else {
        setResults(data);
        // Salvar no cache
        setCache(state.searchQuery, searchParams, data);
        console.log('Resultados salvos no cache para:', state.searchQuery);
      }
    } catch (error) {
      console.error('Erro na busca:', error);
      setError((error as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const handleGetRecommendations = async (niche: string) => {
    setLoading(true);
    setError(null);

    const searchParams = {
      niche,
      limit: 50
    };

    // Verificar se já temos resultados em cache para este nicho
    const cacheKey = `niche_${niche}_${searchParams.limit}`;
    if (state.lastSearchQuery === cacheKey && JSON.stringify(state.lastSearchParams) === JSON.stringify(searchParams)) {
      console.log('Usando resultados em cache para nicho:', niche);
      setResults(state.cachedResults);
      setLoading(false);
      return;
    }

    try {
      const data = await getRecommendations(searchParams);

      // Se retornou array vazio, provavelmente é erro de quota
      if (data.length === 0) {
        setError(t('pages.channelDiscovery.youtubeQuotaError', 'Limite diário da API do YouTube atingido. Tente novamente amanhã ou use termos de busca mais específicos.'));
      } else {
        setResults(data);
        // Salvar no cache
        setCache(cacheKey, searchParams, data);
        console.log('Resultados de nicho salvos no cache para:', niche);
      }
    } catch (error) {
      console.error('Erro nas recomendações:', error);
      setError((error as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const formatNumber = (num: number) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
    return num.toString();
  };

  const handleAnalyzeChannel = async (channel: ChannelResult) => {
    setAnalysisLoading(channel.channel_id);
    try {
      // Primeiro adiciona o canal ao rastreamento (se ainda não estiver)
      if (!isChannelTracked(channel.channel_id)) {
        try {
          const autoCategory = autoCategorizeChannel(channel.title, channel.description);
          await addChannel(channel.channel_id, autoCategory);
          // Atualizar lista de canais rastreados
          addTrackedChannel(channel.channel_id);
        } catch (error) {
          const errorMessage = (error as Error).message;
          if (!errorMessage.includes('already exists') && !errorMessage.includes('já existe')) {
            throw error;
          }
          // Canal já está rastreado, continua com a análise
        }
      }

      // Agora busca a análise detalhada
      const analysis = await analyzeChannel(channel.channel_id);

      // TODO: Criar um modal ou página para exibir a análise
      // Por enquanto, mostrar um resumo em alert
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

      // Tratamento amigável de erros sem estourar no frontend
      if (errorMessage.includes('não encontrado')) {
        toast.error(`Canal "${channel.title}" não encontrado. Tente adicionar o canal ao rastreamento primeiro.`);
      } else if (errorMessage.includes('Faça login')) {
        toast.error(t('pages.channelDiscovery.needLoginAnalyze', 'Você precisa estar logado para analisar canais. Faça login e tente novamente.'));
      } else if (errorMessage.includes('quota') || errorMessage.includes('exceeded')) {
        toast.warning('Limite diário da API do YouTube atingido. Tente novamente amanhã.');
      } else if (errorMessage.includes('conecte sua conta Google')) {
        toast.info(t('pages.channelDiscovery.connectGoogle', 'Conecte sua conta Google para ver analytics detalhados. Vá em Configurações > Conectar conta Google.'));
      } else if (errorMessage.includes('API key') || errorMessage.includes('não configurada') || errorMessage.includes('Configuração de Dados Híbridos')) {
        toast.error(t('pages.channelDiscovery.apiNotConfigured', 'API do YouTube não configurada'), {
          description: t('pages.channelDiscovery.apiNotConfiguredDesc', 'Configure a API key em Configurações > Configuração de Dados Híbridos para analisar canais.'),
          duration: 6000
        });
      } else {
        toast.error(`Não foi possível analisar o canal "${channel.title}". Verifique sua conexão e tente novamente.`);
      }
    } finally {
      setAnalysisLoading(null);
    }
  };

  const handleAddToTracking = async (channel: ChannelResult) => {
    // Se já está rastreado, não faz nada
    if (isChannelTracked(channel.channel_id)) {
      return;
    }

    setTrackingLoading(channel.channel_id);
    try {
      const autoCategory = autoCategorizeChannel(channel.title, channel.description);
      await addChannel(channel.channel_id, autoCategory);

      // Atualizar lista de canais rastreados
      addTrackedChannel(channel.channel_id);

      // Mostrar mensagem de sucesso mais amigável
      const categoryMsg = autoCategory ? ` (nicho: ${autoCategory})` : '';
      toast.success(`Canal "${channel.title}" adicionado ao rastreamento!${categoryMsg}`, {
        description: t('pages.channelDiscovery.nowYouCanMetrics', 'Agora você pode: Ver as métricas na página "Rastreador de Canais" • Analisar o desempenho detalhado • Comparar com outros canais'),
        duration: 4000
      });
    } catch (error) {
      console.error('Erro ao adicionar canal:', error);
      const errorMessage = (error as Error).message;

      // Tratamento amigável de erros sem estourar no frontend
      if (errorMessage.includes('already exists') || errorMessage.includes('já existe')) {
        // Já está rastreado, atualizar o estado
        addTrackedChannel(channel.channel_id);
        toast.info(`Canal "${channel.title}" já está sendo rastreado!`, {
          description: t('pages.channelDiscovery.youCanMetricsUpdated', 'Você pode: Ver as métricas atualizadas em "Rastreador de Canais" • Analisar o desempenho clicando em "Analisar Canal"'),
          duration: 4000
        });
      } else if (errorMessage.includes('quota') || errorMessage.includes('exceeded')) {
        toast.warning('Limite diário da API do YouTube atingido. Tente novamente amanhã ou use termos de busca mais específicos.');
      } else if (errorMessage.includes('Faça login')) {
        toast.error(t('pages.channelDiscovery.needLoginAdd', 'Você precisa estar logado para adicionar canais. Faça login e tente novamente.'));
      } else if (errorMessage.includes('API key') || errorMessage.includes('não configurada') || errorMessage.includes('Configuração de Dados Híbridos')) {
        toast.error(t('pages.channelDiscovery.apiNotConfigured', 'API do YouTube não configurada'), {
          description: t('pages.channelDiscovery.apiNotConfiguredDescAdd', 'Configure a API key em Configurações > Configuração de Dados Híbridos para adicionar canais.'),
          duration: 6000
        });
      } else {
        toast.error(`Não foi possível adicionar o canal "${channel.title}". Verifique sua conexão e tente novamente.`);
      }
    } finally {
      setTrackingLoading(null);
    }
  };

  return (
    <div data-slot="channel-discovery" className="flex min-w-0 flex-col gap-6">
      {/* Tabs */}
      <div className="flex gap-2 border-b border-border">
        <button
          onClick={() => setActiveTab('search')}
          className={cn(
            'px-4 py-2 text-sm font-medium transition-colors',
            activeTab === 'search'
              ? 'text-brand border-b-2 border-brand'
              : 'text-foreground-subtle hover:text-foreground'
          )}
        >
          <Search className="mr-2 inline h-4 w-4" />
          {t('pages.channelDiscovery.searchChannels', 'Buscar canais')}
        </button>
        <button
          onClick={() => setActiveTab('niches')}
          className={cn(
            'px-4 py-2 text-sm font-medium transition-colors',
            activeTab === 'niches'
              ? 'text-brand border-b-2 border-brand'
              : 'text-foreground-subtle hover:text-foreground'
          )}
        >
          <Globe className="mr-2 inline h-4 w-4" />
          {t('pages.channelDiscovery.nichesTab', 'Nichos')}
        </button>
      </div>

      {/* Error Message */}
      {state.error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4">
          <div className="flex items-start gap-3">
            <div className="text-red-500">
              <svg className="h-5 w-5" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
              </svg>
            </div>
            <div className="flex-1">
              <h3 className="text-sm font-medium text-red-800">{t('pages.channelDiscovery.searchError', 'Erro na busca')}</h3>
              <p className="mt-1 text-sm text-red-700">{state.error}</p>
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

      {/* Filtros, nichos e resultados */}
      <div className="card-neon rounded-xl border bg-surface-raised p-5 transition-all duration-300 hover:border-brand/30">
        <div className="grid gap-4 md:grid-cols-4">
          {activeTab === 'search' && (
            <div className="md:col-span-2">
              <label className="mb-2 block text-sm font-medium text-foreground">
                {t('pages.channelDiscovery.keywordLabel', 'Palavra-chave')}
              </label>
              <div className="flex gap-2">
                <Input
                  placeholder={t('pages.channelDiscovery.keywordPlaceholder', 'Ex: tecnologia, gaming, culinária...')}
                  value={state.searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="flex-1"
                />
                <Button onClick={handleSearch} disabled={state.loading}>
                  <Search className="h-4 w-4" />
                </Button>
              </div>
            </div>
          )}

          <div>
            <label className="mb-2 block text-sm font-medium text-foreground">
              {t('pages.channelDiscovery.minSubscribersLabel', 'Mínimo de Inscritos')}
            </label>
            <Input
              type="number"
              value={minSubscribers}
              onChange={(e) => setMinSubscribers(Number(e.target.value))}
              placeholder={t('channelDiscoveryExt.minSubsPlaceholder', '10.000')}
            />
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium text-foreground">
              {t('pages.channelDiscovery.maxSubscribersLabel', 'Máximo de Inscritos')}
            </label>
            <Input
              type="number"
              value={maxSubscribers}
              onChange={(e) => setMaxSubscribers(e.target.value)}
              placeholder={t('channelDiscoveryExt.optionalPlaceholder', 'Opcional')}
            />
          </div>
        </div>
      </div>

      {/* Nichos: input + grid do banco */}
      {activeTab === 'niches' && (
        <div className="space-y-4">
          <div className="card-neon rounded-xl border bg-muted/20 p-4">
            <label className="mb-2 block text-sm font-medium text-foreground">
              {t('pages.channelDiscovery.typeNicheLabel', 'Digite um nicho')}
            </label>
            <div className="flex gap-2">
              <Input
                placeholder={t('pages.channelDiscovery.typeNichePlaceholder', 'Ex: Tecnologia, Finanças, Educação...')}
                value={customNicheInput}
                onChange={(e) => setCustomNicheInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && customNicheInput.trim() && handleGetRecommendations(customNicheInput.trim())}
                className="flex-1"
              />
              <Button
                onClick={() => customNicheInput.trim() && handleGetRecommendations(customNicheInput.trim())}
                disabled={!customNicheInput.trim() || state.loading}
              >
                <Search className="mr-2 h-4 w-4" />
                {t('pages.channelDiscovery.searchByNiche', 'Buscar canais')}
              </Button>
            </div>
          </div>
          <div>
            <p className="mb-2 text-sm font-medium text-foreground-subtle">
              {t('pages.channelDiscovery.nichesFromDb', 'Nichos e subnichos do sistema')}
            </p>
            {nichesLoading ? (
              <div className="flex items-center gap-2 py-8 text-foreground-subtle">
                <span className="size-5 animate-spin rounded-full border-2 border-brand border-t-transparent" />
                {t('pages.channelDiscovery.loadingNiches', 'Carregando nichos...')}
              </div>
            ) : nichesFromDb.length === 0 ? (
              <p className="py-4 text-sm text-muted-foreground">
                {t('pages.channelDiscovery.noNichesFromDb', 'Nenhum nicho encontrado no sistema. Use o campo acima para digitar um nicho.')}
              </p>
            ) : (
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {nichesFromDb.map(({ niche, subniches }) => (
                  <div key={niche.id} className="card-neon rounded-xl border bg-surface-raised p-4 transition-all duration-300 hover:border-brand/30">
                    <button
                      type="button"
                      onClick={() => handleGetRecommendations(niche.name)}
                      className="w-full text-left"
                    >
                      <h3 className="font-semibold text-foreground">{translateNicheName(niche.name)}</h3>
                      {niche.category && (
                        <p className="text-xs text-foreground-subtle">{niche.category}</p>
                      )}
                    </button>
                    {subniches.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5 border-t border-border pt-2">
                        {subniches.map((sub) => (
                          <button
                            key={sub.id}
                            type="button"
                            onClick={() => handleGetRecommendations(sub.name)}
                            className="rounded-md border border-border bg-muted/50 px-2 py-1 text-xs font-medium text-foreground-subtle transition-colors hover:bg-muted hover:text-foreground"
                          >
                            {translateNicheName(sub.name)}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Results */}
      {state.results.length > 0 && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-foreground">
              {t('pages.channelDiscovery.channelsFound', '{{count}} canais encontrados').replace('{{count}}', String(state.results.length))}
            </h2>
            {state.usingCache && (
              <div className="flex items-center gap-2 text-sm text-green-600 bg-green-50 px-3 py-1 rounded-full">
                <div className="h-2 w-2 bg-green-600 rounded-full"></div>
                {t('pages.channelDiscovery.resultsCached', 'Resultados em cache')}
              </div>
            )}
            <div className="text-sm text-foreground-subtle">
              {t('pages.channelDiscovery.sortedByRelevance', 'Ordenado por relevância')}
            </div>
          </div>

          <div className="space-y-4">
            {state.results.map((channel: ChannelResult) => (
              <div
                key={channel.channel_id}
                className="card-neon rounded-xl border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/30"
              >
                <div className="flex gap-4">
                  <img
                    src={channel.thumbnail_url}
                    alt={channel.title}
                    referrerPolicy="no-referrer"
                    className="h-16 w-16 rounded-lg object-cover"
                    onError={(e) => {
                      e.currentTarget.src = 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="64" height="64"%3E%3Crect width="64" height="64" fill="%23ccc"/%3E%3Ctext x="50%25" y="50%25" text-anchor="middle" dy=".3em"%3ENo Img%3C/text%3E%3C/svg%3E';
                    }}
                  />
                  <div className="flex-1">
                    <div className="flex items-start justify-between">
                      <div>
                        <h3 className="font-semibold text-foreground">{channel.title}</h3>
                        <p className="mt-1 text-sm text-foreground-subtle line-clamp-2">
                          {channel.description}
                        </p>
                      </div>
                      {channel.recommendation_score && (
                        <div className="ml-4 rounded-lg bg-brand px-3 py-1 text-sm font-semibold text-brand-foreground">
                          {channel.recommendation_score}%
                        </div>
                      )}
                    </div>

                    <div className="mt-4 grid grid-cols-2 gap-4 md:grid-cols-5">
                      <div className="flex items-center gap-2">
                        <Users className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">Inscritos</div>
                          <div className="text-sm font-medium text-foreground">
                            {formatNumber(channel.subscriber_count)}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Eye className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">{t('pages.channelDiscovery.viewsPerVideo', 'Views/vídeo')}</div>
                          <div className="text-sm font-medium text-foreground">
                            {formatNumber(channel.avg_views_per_video)}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <BarChart3 className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">{t('pages.channelDiscovery.videosLabel', 'Vídeos')}</div>
                          <div className="text-sm font-medium text-foreground">
                            {channel.video_count}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <TrendingUp className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">Engajamento</div>
                          <div className="text-sm font-medium text-foreground">
                            {channel.engagement_rate ? `${channel.engagement_rate.toFixed(1)}%` : 'N/A'}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Globe className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">{t('pages.channelDiscovery.countryLabel', 'País')}</div>
                          <div className="text-sm font-medium text-foreground">
                            {channel.country}
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="mt-4 flex flex-wrap gap-2">
                      <a
                        href={`${YOUTUBE_CHANNEL}${channel.channel_id}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex h-8 items-center justify-center gap-1.5 rounded-md border border-border bg-surface px-3 text-sm font-medium text-foreground hover:bg-muted hover:border-brand/30 transition-colors"
                        title={t('pages.channelDiscovery.openChannel', 'Abrir canal no YouTube')}
                      >
                        <ExternalLink className="h-4 w-4" />
                        {t('pages.channelDiscovery.openChannelButton', 'Abrir canal')}
                      </a>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleAnalyzeChannel(channel)}
                        disabled={state.analysisLoading === channel.channel_id || state.trackingLoading === channel.channel_id}
                      >
                        {state.analysisLoading === channel.channel_id ? (
                          <>
                            <div className="mr-2 h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent"></div>
                            Analisando...
                          </>
                        ) : (
                          'Analisar Canal'
                        )}
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => handleAddToTracking(channel)}
                        disabled={
                          state.trackingLoading === channel.channel_id ||
                          state.analysisLoading === channel.channel_id ||
                          isChannelTracked(channel.channel_id)
                        }
                      >
                        {state.trackingLoading === channel.channel_id ? (
                          <>
                            <div className="mr-2 h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent"></div>
                            Adicionando...
                          </>
                        ) : isChannelTracked(channel.channel_id) ? (
                          <>
                            <div className="mr-2 h-4 w-4">✓</div>
                            Já Rastreado
                          </>
                        ) : (
                          t('pages.channelDiscovery.addToTracker', 'Adicionar ao rastreador')
                        )}
                      </Button>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {state.loading && (
        <div className="flex items-center justify-center py-12">
          <div className="text-center">
            <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-brand border-t-transparent"></div>
            <p className="mt-4 text-foreground-subtle">Buscando canais...</p>
          </div>
        </div>
      )}
    </div>
  );
}
