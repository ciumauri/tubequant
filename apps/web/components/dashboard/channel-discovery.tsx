'use client';

import { useState, useEffect } from 'react';
import { Link } from '@/components/link'
import { useRouter } from 'next/navigation';
import { Search, TrendingUp, Globe, BarChart3, Users, Eye, Clock, ScanLine, Lock, Sparkles, Zap, ExternalLink, Rocket } from 'lucide-react';

const YOUTUBE_WATCH = 'https://www.youtube.com/watch?v=';
const YOUTUBE_CHANNEL = 'https://www.youtube.com/channel/';
const DEFAULT_THUMB = (videoId: string) => `https://img.youtube.com/vi/${videoId}/mqdefault.jpg`;

const CHANNEL_MODEL_STORAGE_KEY = 'tubequant_channel_discovery_model_state';

function loadSavedModelState(): { modelUrl: string; modelResult: ChannelModelResponse; strategyTitles: string[] } | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(CHANNEL_MODEL_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { modelUrl?: string; modelResult?: ChannelModelResponse; strategyTitles?: string[] };
    if (!parsed?.modelResult?.channel_id || !Array.isArray(parsed.modelResult.top_videos)) return null;
    const strategyTitles = Array.isArray(parsed.strategyTitles) ? parsed.strategyTitles : [];
    return {
      modelUrl: typeof parsed.modelUrl === 'string' ? parsed.modelUrl : '',
      modelResult: parsed.modelResult as ChannelModelResponse,
      strategyTitles,
    };
  } catch {
    return null;
  }
}

function saveModelState(modelUrl: string, modelResult: ChannelModelResponse, strategyTitles?: string[]) {
  if (typeof window === 'undefined') return;
  try {
    sessionStorage.setItem(
      CHANNEL_MODEL_STORAGE_KEY,
      JSON.stringify({ modelUrl, modelResult, strategyTitles: strategyTitles ?? [] })
    );
  } catch {
    // ignore quota or parse errors
  }
}

function formatPublishedAgo(isoDate: string | null | undefined): string | null {
  if (!isoDate) return null;
  const d = new Date(isoDate);
  if (Number.isNaN(d.getTime())) return null;
  const now = new Date();
  const diffMs = now.getTime() - d.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  if (diffDays >= 365) {
    const years = Math.floor(diffDays / 365);
    return years === 1 ? 'há 1 ano' : `há ${years} anos`;
  }
  if (diffDays >= 30) {
    const months = Math.floor(diffDays / 30);
    return months === 1 ? 'há 1 mês' : `há ${months} meses`;
  }
  if (diffDays > 0) return diffDays === 1 ? 'há 1 dia' : `há ${diffDays} dias`;
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
  if (diffHours > 0) return diffHours === 1 ? 'há 1 hora' : `há ${diffHours} horas`;
  return null;
}
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { searchChannels, getRecommendations } from '@/lib/api/discovery';
import { getNiches, getSubnichesByNicheId, type NicheWithScore, type SubnicheWithScore } from '@/lib/api/starter';
import { addChannel, analyzeChannel, listChannels, modelChannel, modelChannelStrategy, type ChannelModelResponse } from '@/lib/api/channels';
import { useDiscovery } from '@/contexts/DiscoveryContext';
import { useAuth } from '@/lib/contexts/auth-context';
import { toast } from '@/lib/utils/toast';
import { autoCategorizeChannel } from '@/lib/utils/category-auto';
import { translateNicheName } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage';
import { bootstrapLaunchFromChannelModel } from '@/lib/utils/bootstrap-launch-from-channel-model';
import { LaunchLimitError } from '@/lib/api/launch-limit-error';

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

const CHANNEL_MODEL_PLANS = ['creator', 'pro', 'enterprise'];

/** Nicho do banco com subnichos carregados (para aba Nichos). */
interface NicheWithSubniches {
  niche: NicheWithScore;
  subniches: SubnicheWithScore[];
}

export function ChannelDiscovery() {
  useLocale();
  const router = useRouter();
  const { user } = useAuth();
  const [selectedNiche, setSelectedNiche] = useState('');
  const [minSubscribers, setMinSubscribers] = useState(10000);
  const [maxSubscribers, setMaxSubscribers] = useState('');
  const [activeTab, setActiveTab] = useState<'search' | 'niches' | 'model'>('search');

  const [modelUrl, setModelUrl] = useState('');
  const [modelLoading, setModelLoading] = useState(false);
  const [modelResult, setModelResult] = useState<ChannelModelResponse | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);

  const [strategyLoading, setStrategyLoading] = useState(false);
  const [strategyTitles, setStrategyTitles] = useState<string[]>([]);
  const [createLaunchLoading, setCreateLaunchLoading] = useState(false);

  const canUseChannelModel = CHANNEL_MODEL_PLANS.includes((user?.subscription_plan || 'starter').toLowerCase());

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

  // Restaurar estado da última pesquisa do Modelador de Canal (sessionStorage), incluindo estratégias geradas
  useEffect(() => {
    const saved = loadSavedModelState();
    if (saved?.modelResult) {
      setModelUrl(saved.modelUrl);
      setModelResult(saved.modelResult);
      setModelError(null);
      setStrategyTitles(saved.strategyTitles ?? []);
    }
  }, []);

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

  const handleModelChannel = async () => {
    const url = modelUrl.trim();
    if (!url) {
      toast.error(t('pages.channelDiscovery.modelUrlRequired', 'Cole a URL ou o ID do canal.'));
      return;
    }
    setModelLoading(true);
    setModelError(null);
    setModelResult(null);
    setStrategyTitles([]);
    try {
      const data = await modelChannel(url);
      setModelResult(data);
      setStrategyTitles([]);
      saveModelState(url, data, []);
      toast.success(t('pages.channelDiscovery.modelSuccess', 'Raio-X do canal gerado com sucesso!'));
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setModelError(msg);
      toast.error(msg);
    } finally {
      setModelLoading(false);
    }
  };

  const handleCreateLaunchFromModel = async (referenceVideoId?: string | null) => {
    if (!modelResult) return;
    setCreateLaunchLoading(true);
    try {
      const r = await bootstrapLaunchFromChannelModel(modelResult);
      const q = new URLSearchParams();
      q.set('launch_id', r.launchId);
      if (referenceVideoId) {
        q.set('reference_video_id', referenceVideoId);
        const v = modelResult.top_videos.find((x) => x.id === referenceVideoId);
        if (v?.title) q.set('reference_video_title', v.title);
      }
      let nicheHint: string;
      if (!r.nicheMatched) {
        nicheHint = t(
          'pages.channelDiscovery.createLaunchNicheManual',
          'Escolha o nicho em Meu Lançamento se o sistema não encontrou correspondência automática.'
        );
      } else if (r.nicheMatchSource === 'opportunity_fallback' && r.nicheLabel) {
        nicheHint = t(
          'pages.channelDiscovery.createLaunchNicheOpportunity',
          'Pouca sobreposição de texto com o catálogo; aplicamos o nicho com melhor score de mercado: {{label}}. Ajuste no Meu Lançamento se preferir.'
        ).replace('{{label}}', r.nicheLabel);
      } else if (r.nicheLabel) {
        nicheHint = t('pages.channelDiscovery.createLaunchNicheMatched', 'Nicho sugerido: {{label}}.').replace(
          '{{label}}',
          r.nicheLabel
        );
      } else {
        nicheHint = t(
          'pages.channelDiscovery.createLaunchNicheMatchedShort',
          'Nicho do catálogo aplicado ao lançamento.'
        );
      }
      toast.success(
        t('pages.channelDiscovery.createLaunchSuccess', 'Lançamento criado. Abrindo Meu Lançamento…'),
        { description: nicheHint, duration: 6000 }
      );
      router.push(`/dashboard/my-launch?${q.toString()}`);
    } catch (e) {
      if (e instanceof LaunchLimitError) {
        toast.error(
          t('pages.channelDiscovery.createLaunchLimit', 'Limite de lançamentos do plano atingido.'),
          {
            description: t(
              'pages.channelDiscovery.createLaunchLimitDesc',
              'Arquive um lançamento antigo ou faça upgrade para criar outro slot.'
            ),
            duration: 7000,
          }
        );
        return;
      }
      const msg = e instanceof Error ? e.message : String(e);
      toast.error(msg);
    } finally {
      setCreateLaunchLoading(false);
    }
  };

  const handleModelChannelStrategy = async () => {
    if (!modelResult?.pillars?.length) return;
    setStrategyLoading(true);
    try {
      const labels = modelResult.pillars.map((p: { topic_label?: string }) => (p.topic_label || '').trim()).filter(Boolean);
      const { suggested_strategy_titles } = await modelChannelStrategy(labels, modelResult.channel_title);
      const titles = suggested_strategy_titles || [];
      setStrategyTitles(titles);
      if (titles.length > 0) {
        saveModelState(modelUrl, modelResult, titles);
        toast.success(t('pages.channelDiscovery.strategySuccess', '3 ideias de estratégia geradas!'));
      }
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      toast.error(msg);
    } finally {
      setStrategyLoading(false);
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
        <button
          onClick={() => setActiveTab('model')}
          className={cn(
            'px-4 py-2 text-sm font-medium transition-colors',
            activeTab === 'model'
              ? 'text-brand border-b-2 border-brand'
              : 'text-foreground-subtle hover:text-foreground'
          )}
        >
          <ScanLine className="mr-2 inline h-4 w-4" />
          {t('pages.channelDiscovery.modelTab', 'Modelar Canal')}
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

      {/* Motor D: Modelar Canal tab */}
      {activeTab === 'model' && (
        <div className="space-y-6">
          {!canUseChannelModel ? (
            <div className="relative overflow-hidden rounded-xl border border-amber-500/30 bg-amber-500/5 p-8 text-center">
              <div className="absolute inset-0 bg-linear-to-b from-transparent to-black/5" />
              <div className="relative">
                <Lock className="mx-auto h-12 w-12 text-amber-500" />
                <h3 className="mt-4 text-lg font-semibold text-foreground">
                  {t('pages.channelDiscovery.modelProOnly', 'Modelagem de Canal — plano Creator ou Pro')}
                </h3>
                <p className="mx-auto mt-2 max-w-md text-sm text-foreground-subtle">
                  {t('pages.channelDiscovery.modelProOnlyDesc', 'Cole o link de um canal e receba o Raio-X: pilares de conteúdo, tendência e 5 ideias de títulos geradas por IA. Desbloqueie com o plano Creator ou Pro.')}
                </p>
                <Button asChild className="mt-6">
                  <Link href="/dashboard/billing">
                    {t('pages.channelDiscovery.upgradeToUnlock', 'Fazer upgrade para desbloquear')}
                  </Link>
                </Button>
              </div>
            </div>
          ) : (
            <>
              <div className="card-neon rounded-xl border bg-surface-raised p-5">
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.modelUrlLabel', 'URL ou ID do canal')}
                </label>
                <div className="flex gap-2">
                  <Input
                    placeholder="https://youtube.com/@canal ou https://youtube.com/channel/UC..."
                    value={modelUrl}
                    onChange={(e) => { setModelUrl(e.target.value); setModelError(null); }}
                    onKeyDown={(e) => e.key === 'Enter' && handleModelChannel()}
                    className="flex-1"
                  />
                  <Button onClick={handleModelChannel} disabled={modelLoading}>
                    {modelLoading ? (
                      <>
                        <span className="mr-2 size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                        {t('pages.channelDiscovery.modelGenerating', 'Gerando...')}
                      </>
                    ) : (
                      <>
                        <Sparkles className="mr-2 h-4 w-4" />
                        {t('pages.channelDiscovery.modelCta', 'Gerar Raio-X')}
                      </>
                    )}
                  </Button>
                </div>
                {modelError && (
                  <p className="mt-2 text-sm text-destructive">{modelError}</p>
                )}
              </div>

              {modelResult && (
                <div className="space-y-6">
                  {/* Card do canal com métricas claras */}
                  <div className="card-neon overflow-hidden rounded-xl border bg-surface-raised shadow-sm">
                    <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-start sm:gap-6">
                      <div className="flex items-center gap-4">
                        {modelResult.channel_thumbnail_url && (
                          <img
                            src={modelResult.channel_thumbnail_url}
                            alt=""
                            referrerPolicy="no-referrer"
                            className="h-20 w-20 shrink-0 rounded-full object-cover ring-2 ring-border"
                          />
                        )}
                        <div>
                          <h2 className="text-xl font-semibold text-foreground">{modelResult.channel_title}</h2>
                          <p className="mt-0.5 text-sm text-foreground-subtle">
                            {t('pages.channelDiscovery.modelVideosAnalyzed', '{{count}} vídeos analisados (últimos 6 meses)').replace('{{count}}', String(modelResult.total_videos_analyzed))}
                          </p>
                          <span className={cn(
                            'mt-2 inline-block rounded-full px-2.5 py-0.5 text-xs font-medium',
                            modelResult.trend === 'up' && 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400',
                            modelResult.trend === 'down' && 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400',
                            modelResult.trend === 'stable' && 'bg-muted text-muted-foreground'
                          )}>
                            {modelResult.trend === 'up' && t('pages.channelDiscovery.trendUp', 'Em alta')}
                            {modelResult.trend === 'down' && t('pages.channelDiscovery.trendDown', 'Em queda')}
                            {modelResult.trend === 'stable' && t('pages.channelDiscovery.trendStable', 'Estável')}
                          </span>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-4 sm:ml-auto sm:gap-6">
                        <div className="flex min-w-0 items-center gap-2 rounded-lg border border-border bg-muted/30 px-4 py-2.5">
                          <Users className="h-5 w-5 shrink-0 text-muted-foreground" aria-hidden />
                          <div>
                            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                              {t('pages.channelDiscovery.metricSubscribers', 'Inscritos')}
                            </p>
                            <p className="text-lg font-semibold tabular-nums text-foreground">
                              {modelResult.channel_subscriber_count != null
                                ? formatNumber(modelResult.channel_subscriber_count)
                                : '—'}
                            </p>
                          </div>
                        </div>
                        <div className="flex min-w-0 items-center gap-2 rounded-lg border border-border bg-muted/30 px-4 py-2.5">
                          <BarChart3 className="h-5 w-5 shrink-0 text-muted-foreground" aria-hidden />
                          <div>
                            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                              {t('pages.channelDiscovery.metricVideos', 'Vídeos no canal')}
                            </p>
                            <p className="text-lg font-semibold tabular-nums text-foreground">
                              {modelResult.channel_video_count != null
                                ? formatNumber(modelResult.channel_video_count)
                                : '—'}
                            </p>
                          </div>
                        </div>
                        <div className="flex min-w-0 items-center gap-2 rounded-lg border border-border bg-muted/30 px-4 py-2.5">
                          <Eye className="h-5 w-5 shrink-0 text-muted-foreground" aria-hidden />
                          <div>
                            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                              {t('pages.channelDiscovery.metricTotalViews', 'Visualizações totais')}
                            </p>
                            <p className="text-lg font-semibold tabular-nums text-foreground">
                              {modelResult.channel_view_count != null
                                ? formatNumber(modelResult.channel_view_count)
                                : '—'}
                            </p>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="rounded-xl border border-brand/35 bg-brand/5 p-5">
                    <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0">
                        <h3 className="text-sm font-semibold text-foreground">
                          {t(
                            'pages.channelDiscovery.createLaunchTitle',
                            'Criar lançamento a partir deste canal'
                          )}
                        </h3>
                        <p className="mt-1 text-sm text-foreground-subtle">
                          {t(
                            'pages.channelDiscovery.createLaunchDesc',
                            'Cria um lançamento em Meus Lançamentos, importa o canal no otimizador, sugere nicho/subnicho pelo Raio-X e pré-preenche a validação do Dia 1 (sem abrir o Gerador de Roteiro solto). Os roteiros ficam no fluxo do Meu Lançamento.'
                          )}
                        </p>
                      </div>
                      <Button
                        type="button"
                        className="shrink-0 gap-2 sm:self-center"
                        onClick={() => void handleCreateLaunchFromModel()}
                        disabled={createLaunchLoading}
                      >
                        {createLaunchLoading ? (
                          <>
                            <span className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                            {t('pages.channelDiscovery.createLaunchWorking', 'Criando…')}
                          </>
                        ) : (
                          <>
                            <Rocket className="h-4 w-4" />
                            {t('pages.channelDiscovery.createLaunchCta', 'Criar lançamento')}
                          </>
                        )}
                      </Button>
                    </div>
                  </div>

                  {modelResult.pillars.length > 0 && (
                    <div className="card-neon rounded-xl border bg-surface-raised p-5">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <h3 className="text-sm font-semibold text-foreground">
                          {t('pages.channelDiscovery.pillarsTitle', 'Top 3 assuntos (por views)')}
                        </h3>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={handleModelChannelStrategy}
                          disabled={strategyLoading}
                          className="shrink-0 border-amber-500/30 bg-amber-500/5 text-foreground hover:bg-amber-500/10"
                        >
                          {strategyLoading ? (
                            <>
                              <span className="mr-2 size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                              {t('pages.channelDiscovery.strategyGenerating', 'Gerando...')}
                            </>
                          ) : (
                            <>
                              <span className="mr-2" aria-hidden>🤖</span>
                              {t('pages.channelDiscovery.strategyCtaShort', 'gerar estratégias')}
                            </>
                          )}
                        </Button>
                      </div>
                      <ul className="mt-3 space-y-2">
                        {modelResult.pillars.map((p, i) => (
                          <li key={i} className="flex items-center justify-between rounded-lg bg-muted/50 px-3 py-2">
                            <span className="font-medium text-foreground">{p.topic_label}</span>
                            <span className="text-sm text-foreground-subtle">
                              {p.pct_views}% · {formatNumber(p.avg_views)} views (média) · {p.video_count} vídeos
                            </span>
                          </li>
                        ))}
                      </ul>
                      {strategyTitles.length > 0 && (
                        <div className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/5 p-3">
                          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-foreground-subtle">
                            {t('pages.channelDiscovery.strategyIdeas', '3 ideias que misturam os assuntos')}
                          </h4>
                          <ul className="space-y-2">
                            {strategyTitles.map((title, i) => (
                              <li key={i} className="flex flex-col gap-1 rounded border border-amber-500/20 bg-surface px-2 py-1.5 text-sm sm:flex-row sm:items-center sm:justify-between">
                                <span className="min-w-0 truncate text-foreground">{title}</span>
                                <p className="shrink-0 text-xs text-foreground-subtle">
                                  {t(
                                    'pages.channelDiscovery.titleUseInLaunch',
                                    'Use no Meu Lançamento (Dias 9–18), não no gerador solto.'
                                  )}
                                </p>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}

                  {modelResult.suggested_titles.length > 0 && (
                    <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5">
                      <h3 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                        <Sparkles className="h-4 w-4 text-amber-500" />
                        {t('pages.channelDiscovery.suggestedTitles', '5 ideias de títulos (IA)')}
                      </h3>
                      <ul className="mt-3 space-y-2">
                        {modelResult.suggested_titles.map((title, i) => (
                          <li key={i} className="flex flex-col gap-1 rounded-lg border border-amber-500/20 bg-surface px-3 py-2 sm:flex-row sm:items-center sm:justify-between">
                            <span className="text-sm text-foreground">{title}</span>
                            <p className="text-xs text-foreground-subtle">
                              {t(
                                'pages.channelDiscovery.titleUseInLaunch',
                                'Use no Meu Lançamento (Dias 9–18), não no gerador solto.'
                              )}
                            </p>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {modelResult.top_videos.length > 0 && (() => {
                    const top10 = modelResult.top_videos.slice(0, 10);
                    const avgViews = top10.reduce((s, x) => s + (Number(x.view_count) || 0), 0) / (top10.length || 1);
                    const threshold = 2 * avgViews;
                    const channelTitle = modelResult.channel_title || '—';
                    return (
                      <div className="card-neon rounded-xl border bg-surface-raised p-5">
                        <h3 className="mb-4 text-sm font-semibold text-foreground">
                          {t('pages.channelDiscovery.topVideosTitle', 'Vídeos mais vistos (amostra)')}
                        </h3>
                        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                          {top10.map((v) => {
                            const views = Number(v.view_count) || 0;
                            const is2xAbove = avgViews > 0 && views >= threshold;
                            const thumb = (v as { thumbnail_url?: string; published_at?: string }).thumbnail_url || DEFAULT_THUMB(v.id);
                            const publishedAgo = formatPublishedAgo((v as { published_at?: string }).published_at);
                            const title = (v.title || '').slice(0, 70);
                            return (
                              <div
                                key={v.id}
                                className="card-neon group flex flex-col overflow-hidden rounded-xl border bg-surface-raised transition-colors hover:border-brand/40 hover:bg-surface-raised/80"
                              >
                                <a
                                  href={`${YOUTUBE_WATCH}${v.id}`}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="flex min-h-0 flex-1 flex-col"
                                >
                                  <div className="relative w-full shrink-0 bg-muted aspect-video">
                                    <img src={thumb} alt="" referrerPolicy="no-referrer" className="h-full w-full object-cover" />
                                    {is2xAbove && (
                                      <span
                                        className={cn(
                                          'absolute left-2 top-2 flex items-center gap-0.5 rounded px-1.5 py-0.5 text-xs font-medium',
                                          'bg-amber-500/90 text-white shadow'
                                        )}
                                        title={t('pages.channelDiscovery.badge2xAvg', '2x ou mais que a média da lista')}
                                      >
                                        <Zap className="h-3 w-3" /> 2×
                                      </span>
                                    )}
                                  </div>
                                  <div className="flex flex-1 flex-col p-3">
                                    <p
                                      className="min-w-0 flex-1 truncate text-sm font-medium text-foreground group-hover:text-brand"
                                      title={v.title || undefined}
                                    >
                                      {title}
                                      {title.length >= 70 ? '…' : ''}
                                    </p>
                                    <p className="mt-0.5 truncate text-xs text-foreground-subtle">{channelTitle}</p>
                                    <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
                                      <span className="text-xs text-foreground-subtle">
                                        {formatNumber(v.view_count)} {t('pages.channelDiscovery.viewsLabel', 'visualizações')}
                                      </span>
                                      {publishedAgo && (
                                        <span className="text-xs text-muted-foreground">• {publishedAgo}</span>
                                      )}
                                    </div>
                                  </div>
                                </a>
                                <div className="border-t border-border px-3 py-2">
                                  <button
                                    type="button"
                                    disabled={createLaunchLoading}
                                    onClick={() => void handleCreateLaunchFromModel(v.id)}
                                    className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-brand/15 px-3 py-1.5 text-xs font-medium text-brand hover:bg-brand/25 disabled:pointer-events-none disabled:opacity-60"
                                  >
                                    {createLaunchLoading ? (
                                      <span className="size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />
                                    ) : (
                                      <Rocket className="size-3.5" />
                                    )}
                                    {t('pages.channelDiscovery.createLaunchFromVideoCta', 'Lançamento com este vídeo')}
                                  </button>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })()}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Filtros, nichos e resultados (ocultos na aba Modelar Canal) */}
      {activeTab !== 'model' && (
        <>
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
        </>
      )}
    </div>
  );
}
