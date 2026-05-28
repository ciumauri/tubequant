'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import { Search, TrendingUp, Globe, BarChart3, Users, Eye, ExternalLink, Zap, Info } from 'lucide-react';

import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Link } from '@/components/link';
import { searchChannels, getRecommendations, getDiscoveryTopOutliers, getDiscoveryIndexCountryCounts } from '@/lib/api/discovery';
import { getNiches, getSubnichesByNicheId, type NicheWithScore, type SubnicheWithScore } from '@/lib/api/starter';
import { addChannel, analyzeChannel, listChannels } from '@/lib/api/channels';
import { useDiscovery } from '@/contexts/DiscoveryContext';
import { useAuth } from '@/lib/contexts/auth-context';
import { toast } from '@/lib/utils/toast';
import { autoCategorizeChannel } from '@/lib/utils/category-auto';
import { translateNicheName } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage';
import { YOUTUBE_REGION_ISO_CODES } from '@/lib/youtube-region-codes';
import { ZScoreBadge } from '@/components/discovery/ZScoreBadge';

const YOUTUBE_CHANNEL = 'https://www.youtube.com/channel/';
const YOUTUBE_WATCH = 'https://www.youtube.com/watch?v=';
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

/** Linha para cards na aba Outliers (índice persistido). */
type OutlierFeedCardRow = {
  video_id: string;
  title: string | null;
  thumbnail_url: string | null;
  channel_id: string | null;
  channel_title: string | null;
  view_count: number | null;
  outlier_ratio: number | null;
  channel_sub_count: number | null;
  z_score: number | null;
  /** Baseline do canal no índice (só modo feed persistido). */
  baseline_mean_views: number | null;
  baseline_std_views: number | null;
  baseline_sample_n: number | null;
  published_at: string | null;
  video_format: 'short' | 'long';
  duration_seconds: number | null;
};

function youtubeVideoThumb(videoId: string, thumbnailUrl: string | null) {
  if (thumbnailUrl?.startsWith('http')) return thumbnailUrl;
  return `https://i.ytimg.com/vi/${videoId}/mqdefault.jpg`;
}

/** Recência (filtros da aba Outliers). */
type OutlierRecency = 'all_time' | 'year' | '6months' | '3months' | 'month';

/** Valores iniciais da aba Outliers: formulário já preenchido ao abrir. */
const OUTLIER_FORM_DEFAULTS = {
  minChannelSubs: 10_000,
  maxChannelSubsStr: '500000',
  minVideoViewsStr: '1000',
  maxVideoViewsStr: '5000000',
  minMultiplierStr: '',
  maxMultiplierStr: '100',
  recency: 'all_time' as OutlierRecency,
} as const;

function localeTagForCounts(locale: string): string {
  if (locale === 'pt-BR') return 'pt-BR';
  if (locale === 'es') return 'es';
  return 'en-US';
}

function formatIndexVideoCount(n: number, locale: string): string {
  return new Intl.NumberFormat(localeTagForCounts(locale)).format(n);
}

/** Só dígitos (colar texto / IME não introduz letras). */
function sanitizeDigits(raw: string, maxLen = 14): string {
  return raw.replace(/\D/g, '').slice(0, maxLen);
}

/** Número decimal positivo: dígitos + um separador (`.` ou `,` → `.` interno na digitação). */
function sanitizeDecimalInput(raw: string, maxLen = 12): string {
  let s = raw.replace(/[^\d.,]/g, '');
  if (!s) return '';
  s = s.replace(',', '.');
  const firstDot = s.indexOf('.');
  if (firstDot === -1) return s.replace(/\D/g, '').slice(0, maxLen);
  const intPart = s.slice(0, firstDot).replace(/\D/g, '');
  const frac = s
    .slice(firstDot + 1)
    .replace(/\D/g, '')
    .slice(0, 4);
  if (firstDot === s.length - 1 && !frac) return `${intPart}.`.slice(0, maxLen + 1);
  return (frac ? `${intPart}.${frac}` : intPart).slice(0, maxLen);
}

/** Janela em dias por data de publicação no YouTube (published_at no índice). */
function recencyToDaysAgo(r: OutlierRecency): number | null {
  const m: Record<OutlierRecency, number | null> = {
    all_time: null,
    month: 30,
    '3months': 90,
    '6months': 180,
    year: 365,
  };
  return m[r];
}

export function ChannelDiscovery() {
  const { locale } = useLocale();
  const { user } = useAuth();
  const isAdmin = user?.role === 'ADMIN';
  const [selectedNiche, setSelectedNiche] = useState('');
  const [minSubscribers, setMinSubscribers] = useState(10000);
  const [maxSubscribers, setMaxSubscribers] = useState(OUTLIER_FORM_DEFAULTS.maxChannelSubsStr);
  const [activeTab, setActiveTab] = useState<'search' | 'niches' | 'outliers'>('search');

  const [outlierLoading, setOutlierLoading] = useState(false);
  const [outlierLoadingMore, setOutlierLoadingMore] = useState(false);
  const [outlierError, setOutlierError] = useState<string | null>(null);
  const [outlierQuery, setOutlierQuery] = useState('');

  const [outlierMinSubs, setOutlierMinSubs] = useState(OUTLIER_FORM_DEFAULTS.minChannelSubs);
  const [outlierMaxSubs, setOutlierMaxSubs] = useState(OUTLIER_FORM_DEFAULTS.maxChannelSubsStr);
  const [outlierViewsMin, setOutlierViewsMin] = useState(OUTLIER_FORM_DEFAULTS.minVideoViewsStr);
  const [outlierViewsMax, setOutlierViewsMax] = useState(OUTLIER_FORM_DEFAULTS.maxVideoViewsStr);
  const [outlierMultMin, setOutlierMultMin] = useState(OUTLIER_FORM_DEFAULTS.minMultiplierStr);
  const [outlierMultMax, setOutlierMultMax] = useState(OUTLIER_FORM_DEFAULTS.maxMultiplierStr);
  const [outlierRecency, setOutlierRecency] = useState<OutlierRecency>(OUTLIER_FORM_DEFAULTS.recency);
  const [outlierContentType, setOutlierContentType] = useState<'all' | 'video' | 'short'>('all');
  const [outlierDurationMinStr, setOutlierDurationMinStr] = useState('');
  const [outlierDurationMaxStr, setOutlierDurationMaxStr] = useState('');
  const [outlierRegion, setOutlierRegion] = useState('');
  const [outlierExcludeMusic, setOutlierExcludeMusic] = useState(true);

  /** Contagens no índice persistido por ISO (badges no select Região). */
  const [indexCountryCounts, setIndexCountryCounts] = useState<Record<string, number>>({});
  const [indexTotalVideos, setIndexTotalVideos] = useState<number | null>(null);

  const [feedMinZStr, setFeedMinZStr] = useState('');
  const [feedDaysStr, setFeedDaysStr] = useState('');
  const [feedRows, setFeedRows] = useState<OutlierFeedCardRow[]>([]);
  const [feedHasMore, setFeedHasMore] = useState(false);
  const feedNextOffsetRef = useRef(0);

  const outlierFiltersRef = useRef({
    minSubs: OUTLIER_FORM_DEFAULTS.minChannelSubs,
    maxSubs: OUTLIER_FORM_DEFAULTS.maxChannelSubsStr,
    viewsMin: OUTLIER_FORM_DEFAULTS.minVideoViewsStr,
    viewsMax: OUTLIER_FORM_DEFAULTS.maxVideoViewsStr,
    multMin: OUTLIER_FORM_DEFAULTS.minMultiplierStr,
    multMax: OUTLIER_FORM_DEFAULTS.maxMultiplierStr,
    recency: OUTLIER_FORM_DEFAULTS.recency,
    contentType: 'all' as 'all' | 'video' | 'short',
    durationMin: '',
    durationMax: '',
    region: '',
    excludeMusic: true,
  });
  outlierFiltersRef.current = {
    minSubs: outlierMinSubs,
    maxSubs: outlierMaxSubs,
    viewsMin: outlierViewsMin,
    viewsMax: outlierViewsMax,
    multMin: outlierMultMin,
    multMax: outlierMultMax,
    recency: outlierRecency,
    contentType: outlierContentType,
    durationMin: outlierDurationMinStr,
    durationMax: outlierDurationMaxStr,
    region: outlierRegion,
    excludeMusic: outlierExcludeMusic,
  };

  const selectFieldClass =
    'flex h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground ring-offset-background focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50';

  const formatRegionIndexParen = (n: number) =>
    t('pages.channelDiscovery.regionIndexParen', '({{count}} no índice)').replace(
      '{{count}}',
      formatIndexVideoCount(n, locale),
    );

  const buildOutlierFeedParams = useCallback(() => {
    const f = outlierFiltersRef.current;
    const maxSubsNum =
      f.maxSubs.trim() === '' ? NaN : Number.parseInt(f.maxSubs.replace(/\D/g, ''), 10);
    const viewsMinNum =
      f.viewsMin.trim() === '' ? NaN : Number.parseInt(f.viewsMin.replace(/\D/g, ''), 10);
    const viewsMaxNum =
      f.viewsMax.trim() === '' ? NaN : Number.parseInt(f.viewsMax.replace(/\D/g, ''), 10);
    const multMinNum =
      f.multMin.trim() === '' ? NaN : Number.parseFloat(f.multMin.replace(',', '.'));
    const multMaxNum =
      f.multMax.trim() === '' ? NaN : Number.parseFloat(f.multMax.replace(',', '.'));

    const minZ = feedMinZStr.trim() === '' ? 0 : Number.parseFloat(feedMinZStr.replace(',', '.'));
    const minZScore = Number.isFinite(minZ) && minZ >= 0 ? minZ : 0;
    const dRaw = feedDaysStr.trim();
    let discoveredWithinDays: number | null = null;
    if (dRaw !== '') {
      const parsed = Number.parseFloat(dRaw.replace(',', '.'));
      if (Number.isFinite(parsed) && parsed > 0) discoveredWithinDays = parsed;
    }
    const publishedWithinDays = recencyToDaysAgo(f.recency);

    const regionIso = (f.region || '').trim().toUpperCase();

    const durMinRaw = f.durationMin.trim();
    let durationMinutesFrom: number | undefined;
    if (durMinRaw !== '') {
      const parsed = Number.parseFloat(durMinRaw.replace(',', '.'));
      if (Number.isFinite(parsed) && parsed > 0) durationMinutesFrom = parsed;
    }
    const durMaxRaw = f.durationMax.trim();
    let durationMinutesTo: number | undefined;
    if (durMaxRaw !== '') {
      const parsed = Number.parseFloat(durMaxRaw.replace(',', '.'));
      if (Number.isFinite(parsed) && parsed > 0) durationMinutesTo = parsed;
    }
    if (f.contentType === 'video' && durationMinutesFrom == null) {
      durationMinutesFrom = 1;
    }

    return {
      min_z_score: minZScore,
      days_ago: publishedWithinDays,
      discovered_within_days: discoveredWithinDays ?? undefined,
      q: outlierQuery.trim() || undefined,
      subscribers_min: f.minSubs > 0 ? f.minSubs : undefined,
      subscribers_max: Number.isFinite(maxSubsNum) && maxSubsNum > 0 ? maxSubsNum : undefined,
      views_min: Number.isFinite(viewsMinNum) && viewsMinNum > 0 ? viewsMinNum : undefined,
      views_max: Number.isFinite(viewsMaxNum) && viewsMaxNum > 0 ? viewsMaxNum : undefined,
      multiplier_min: Number.isFinite(multMinNum) && multMinNum > 0 ? multMinNum : undefined,
      multiplier_max: Number.isFinite(multMaxNum) && multMaxNum > 0 ? multMaxNum : undefined,
      ...(regionIso.length === 2 ? { country: regionIso } : {}),
      content_type: f.contentType,
      duration_minutes_from: durationMinutesFrom,
      duration_minutes_to: durationMinutesTo,
      exclude_music: f.excludeMusic,
      limit: 50,
    };
  }, [feedMinZStr, feedDaysStr, outlierQuery]);

  const loadDiscoveryFeed = useCallback(
    async (append: boolean = false, signal?: AbortSignal) => {
      if (append) {
        setOutlierLoadingMore(true);
      } else {
        setOutlierLoading(true);
        feedNextOffsetRef.current = 0;
      }
      setOutlierError(null);
      try {
        const base = buildOutlierFeedParams();
        const offset = append ? feedNextOffsetRef.current : 0;
        const res = await getDiscoveryTopOutliers({
          ...base,
          offset,
        });
        if (signal?.aborted) return;
        const items = Array.isArray(res.items) ? res.items : [];
        const rows: OutlierFeedCardRow[] = items.map((it) => ({
          video_id: it.video_id,
          title: it.title,
          thumbnail_url: it.thumbnail,
          channel_id: it.channel_id,
          channel_title: it.channel,
          view_count: it.stats.views,
          outlier_ratio: it.stats.performance_multiplier,
          channel_sub_count: it.channel_subscriber_count ?? null,
          z_score: it.stats.z_score,
          baseline_mean_views: it.channel_baseline?.mean_view_count ?? null,
          baseline_std_views: it.channel_baseline?.std_view_count ?? null,
          baseline_sample_n: it.channel_baseline?.sample_n ?? null,
          published_at: it.published_at ?? null,
          video_format:
            (it.video_format === 'short' ? 'short' : 'long') as 'short' | 'long',
          duration_seconds:
            it.duration_seconds != null && Number.isFinite(it.duration_seconds)
              ? it.duration_seconds
              : null,
        }));
        if (append) {
          setFeedRows((prev) => {
            const seen = new Set(prev.map((r) => r.video_id));
            const add = rows.filter((r) => !seen.has(r.video_id));
            return [...prev, ...add];
          });
        } else {
          setFeedRows(rows);
        }
        feedNextOffsetRef.current = (res.meta.offset ?? 0) + (res.meta.count ?? items.length);
        setFeedHasMore(Boolean(res.meta.has_more));
        const missingPub = res.meta.published_at_missing_in_index;
        const periodDays = base.days_ago;
        if (
          !append &&
          rows.length === 0 &&
          periodDays != null &&
          periodDays > 0 &&
          typeof missingPub === 'number' &&
          missingPub > 0
        ) {
          setOutlierError(
            t(
              'pages.channelDiscovery.periodIndexBackfillPending',
              'O filtro de período usa a data de publicação no YouTube. Ainda há {{count}} vídeos no índice sem essa data — o servidor está a preencher em segundo plano; tenta de novo em alguns minutos ou usa «Qualquer data».',
            ).replace('{{count}}', String(missingPub)),
          );
        }
      } catch (e) {
        if (signal?.aborted) return;
        const raw = (e instanceof Error ? e.message : String(e ?? '')).trim();
        setOutlierError(
          raw ||
            t(
              'pages.channelDiscovery.feedLoadUnavailable',
              'Não foi possível carregar o feed em cache. Tenta mais tarde.',
            ),
        );
        if (!append) {
          setFeedRows([]);
          setFeedHasMore(false);
          feedNextOffsetRef.current = 0;
        }
      } finally {
        if (signal?.aborted) return;
        if (append) {
          setOutlierLoadingMore(false);
        } else {
          setOutlierLoading(false);
        }
      }
    },
    [buildOutlierFeedParams, t],
  );

  const loadMoreDiscoveryFeed = useCallback(async () => {
    if (!feedHasMore || outlierLoadingMore || outlierLoading) return;
    await loadDiscoveryFeed(true);
  }, [feedHasMore, outlierLoadingMore, outlierLoading, loadDiscoveryFeed]);

  useEffect(() => {
    if (activeTab !== 'outliers') return;
    const ac = new AbortController();
    const timer = window.setTimeout(() => {
      void loadDiscoveryFeed(false, ac.signal);
    }, 250);
    return () => {
      window.clearTimeout(timer);
      ac.abort();
    };
  }, [
    activeTab,
    loadDiscoveryFeed,
    outlierQuery,
    outlierMinSubs,
    outlierMaxSubs,
    outlierViewsMin,
    outlierViewsMax,
    outlierMultMin,
    outlierMultMax,
    outlierRecency,
    outlierContentType,
    outlierDurationMinStr,
    outlierDurationMaxStr,
    outlierRegion,
    outlierExcludeMusic,
    feedMinZStr,
    feedDaysStr,
  ]);

  useEffect(() => {
    if (activeTab !== 'outliers') return;
    let cancelled = false;
    void getDiscoveryIndexCountryCounts()
      .then((res) => {
        if (cancelled) return;
        setIndexCountryCounts(res.by_country ?? {});
        setIndexTotalVideos(Number.isFinite(res.total_indexed) ? res.total_indexed : null);
      })
      .catch(() => {
        if (!cancelled) {
          setIndexCountryCounts({});
          setIndexTotalVideos(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [activeTab]);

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
        <button
          type="button"
          onClick={() => setActiveTab('outliers')}
          className={cn(
            'px-4 py-2 text-sm font-medium transition-colors',
            activeTab === 'outliers'
              ? 'text-brand border-b-2 border-brand'
              : 'text-foreground-subtle hover:text-foreground'
          )}
        >
          <Zap className="mr-2 inline h-4 w-4" />
          {t('pages.channelDiscovery.outliersTab', 'Outliers')}
        </button>
      </div>

      {/* Erro API outliers */}
      {outlierError && activeTab === 'outliers' && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 dark:border-red-900/50 dark:bg-red-950/30">
          <div className="flex items-start gap-3">
            <div className="flex-1">
              <h3 className="text-sm font-medium text-red-800 dark:text-red-200">{t('pages.channelDiscovery.searchError', 'Erro na busca')}</h3>
              <p className="mt-1 text-sm text-red-700 dark:text-red-300">{outlierError}</p>
            </div>
            <button type="button" onClick={() => setOutlierError(null)} className="text-red-500 hover:text-red-700">
              <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
            </button>
          </div>
        </div>
      )}

      {/* Error Message */}
      {state.error && activeTab !== 'outliers' && (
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
        {activeTab === 'search' && (
          <div className="grid gap-4 md:grid-cols-4">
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

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">
                {t('pages.channelDiscovery.minSubscribersLabel', 'Mínimo de Inscritos')}
              </label>
              <Input
                type="text"
                inputMode="numeric"
                autoComplete="off"
                value={minSubscribers ? String(minSubscribers) : ''}
                onChange={(e) => {
                  const d = sanitizeDigits(e.target.value);
                  if (d === '') {
                    setMinSubscribers(0);
                    return;
                  }
                  setMinSubscribers(Number.parseInt(d, 10));
                }}
                placeholder={t('channelDiscoveryExt.minSubsPlaceholder', '10.000')}
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-foreground">
                {t('pages.channelDiscovery.maxSubscribersLabel', 'Máximo de Inscritos')}
              </label>
              <Input
                type="text"
                inputMode="numeric"
                autoComplete="off"
                value={maxSubscribers}
                onChange={(e) => setMaxSubscribers(sanitizeDigits(e.target.value))}
                placeholder={t('channelDiscoveryExt.optionalPlaceholder', 'Opcional')}
              />
            </div>
          </div>
        )}

        {activeTab === 'outliers' && (
          <div className="space-y-4">
            <div className="rounded-lg border border-border border-l-4 border-l-brand bg-muted/25 p-4">
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
                <Info className="size-4 shrink-0 text-brand" aria-hidden />
                {t('pages.channelDiscovery.outliersIndexHowTitle', 'Como aumentar o índice (e o que cada botão faz)')}
              </h3>
              <ol className="list-decimal space-y-2 pl-5 text-sm text-muted-foreground">
                <li>
                  {t(
                    'pages.channelDiscovery.outliersIndexHowStep1',
                    '«Recarregar lista» só lê de novo o que já está no banco. Não abre o YouTube nem acrescenta vídeos.',
                  )}
                </li>
                <li>
                  {t(
                    'pages.channelDiscovery.outliersIndexHowStep2',
                    'Para gravar vídeos novos no índice global: use o Explorador de vídeo — escolha o país, busque termos; cada busca pode atualizar o cache compartilhado.',
                  )}
                </li>
                <li>
                  {isAdmin
                    ? t(
                        'pages.channelDiscovery.outliersIndexHowStep3Admin',
                        'Administrador: em Admin → Monitor Discovery, «Warm-up regional» enfileira ingestão em massa (worker Celery + YOUTUBE_API_KEY no servidor).',
                      )
                    : t(
                        'pages.channelDiscovery.outliersIndexHowStep3User',
                        'Para encher o índice em massa de uma vez, a instalação precisa do job no servidor — fale com quem administra o TubeQuant.',
                      )}
                </li>
              </ol>
              <div className="mt-4 flex flex-wrap gap-2">
                <Link
                  href="/dashboard/video-explorer"
                  className="inline-flex items-center rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground hover:border-brand/40 hover:bg-muted/50"
                >
                  {t('pages.channelDiscovery.outliersLinkOpenExplorer', 'Abrir Explorador de vídeo')}
                </Link>
                {isAdmin ? (
                  <Link
                    href="/dashboard/admin-discovery"
                    className="inline-flex items-center rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground hover:border-brand/40 hover:bg-muted/50"
                  >
                    {t('pages.channelDiscovery.outliersLinkOpenAdminMonitor', 'Monitor Discovery (admin)')}
                  </Link>
                ) : null}
              </div>
            </div>
            <p className="text-sm text-muted-foreground">
              {t(
                'pages.channelDiscovery.feedHelp',
                'Índice global TubeQuant: qualquer usuário logado vê os mesmos outliers aqui (cache compartilhado). No Explorador de vídeo, só você vê os resultados das suas buscas; favoritos ficam no seu lançamento. Para outliers só dos seus canais rastreados, use o Rastreador de Canais.',
              )}
            </p>
            <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
              <div className="min-w-0 flex-1">
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersKeywordLabel', 'Filtrar por palavra no título (opcional)')}
                </label>
                <Input
                  placeholder={t('pages.channelDiscovery.outliersKeywordPlaceholder', '')}
                  value={outlierQuery}
                  onChange={(e) => setOutlierQuery(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && void loadDiscoveryFeed()}
                  className="w-full"
                />
              </div>
              <div className="flex shrink-0 flex-col gap-1">
                <Button type="button" onClick={() => void loadDiscoveryFeed()} disabled={outlierLoading} className="w-full sm:w-auto">
                  {outlierLoading ? (
                    <span className="inline-flex items-center gap-2">
                      <span className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                      {t('pages.channelDiscovery.outliersLoading', 'Carregando…')}
                    </span>
                  ) : (
                    t('pages.channelDiscovery.outliersReloadList', 'Recarregar lista')
                  )}
                </Button>
                <p className="max-w-xs text-xs text-muted-foreground sm:text-right">
                  {t(
                    'pages.channelDiscovery.outliersReloadListHint',
                    'Só atualiza a leitura do cache no servidor.',
                  )}
                </p>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterMinSubs', 'Mín. inscritos do canal')}
                </label>
                <Input
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  value={outlierMinSubs ? String(outlierMinSubs) : ''}
                  onChange={(e) => {
                    const d = sanitizeDigits(e.target.value);
                    if (d === '') {
                      setOutlierMinSubs(0);
                      return;
                    }
                    setOutlierMinSubs(Number.parseInt(d, 10));
                  }}
                  placeholder={String(OUTLIER_FORM_DEFAULTS.minChannelSubs)}
                />
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterMaxSubs', 'Máx. inscritos')}
                </label>
                <Input
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  value={outlierMaxSubs}
                  onChange={(e) => setOutlierMaxSubs(sanitizeDigits(e.target.value))}
                  placeholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                />
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterMinViews', 'Mín. views do vídeo')}
                </label>
                <Input
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  value={outlierViewsMin}
                  onChange={(e) => setOutlierViewsMin(sanitizeDigits(e.target.value))}
                  placeholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                />
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterMaxViews', 'Máx. views do vídeo')}
                </label>
                <Input
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  value={outlierViewsMax}
                  onChange={(e) => setOutlierViewsMax(sanitizeDigits(e.target.value))}
                  placeholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterMinMult', 'Mín. views por inscrito')}
                </label>
                <Input
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  value={outlierMultMin}
                  onChange={(e) => setOutlierMultMin(sanitizeDecimalInput(e.target.value))}
                  placeholder={t('pages.channelDiscovery.outliersMultPlaceholder', 'ex.: 5')}
                />
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterMaxMult', 'Máx. views por inscrito')}
                </label>
                <Input
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  value={outlierMultMax}
                  onChange={(e) => setOutlierMultMax(sanitizeDecimalInput(e.target.value))}
                  placeholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                />
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.feedMinZLabel', 'Z-score mínimo')}
                </label>
                <Input
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  value={feedMinZStr}
                  onChange={(e) => setFeedMinZStr(sanitizeDecimalInput(e.target.value))}
                  placeholder={t('pages.channelDiscovery.feedMinZPlaceholder', '0 = sem filtro')}
                />
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.feedDaysLabel', 'Descobertos há (dias)')}
                </label>
                <Input
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  value={feedDaysStr}
                  onChange={(e) => setFeedDaysStr(sanitizeDecimalInput(e.target.value))}
                  placeholder={t('pages.channelDiscovery.feedDaysPlaceholder', 'Vazio = período')}
                />
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterRecency', 'Descobertos há (período)')}
                </label>
                <select
                  className={selectFieldClass}
                  value={outlierRecency}
                  onChange={(e) => setOutlierRecency(e.target.value as OutlierRecency)}
                >
                  <option value="all_time">{t('pages.channelDiscovery.outliersRecencyAll', 'Qualquer data')}</option>
                  <option value="year">{t('pages.channelDiscovery.outliersRecencyYear', 'Último ano')}</option>
                  <option value="6months">{t('pages.channelDiscovery.outliersRecency6m', 'Últimos 6 meses')}</option>
                  <option value="3months">{t('pages.channelDiscovery.outliersRecency3m', 'Últimos 3 meses')}</option>
                  <option value="month">{t('pages.channelDiscovery.outliersRecencyMonth', 'Último mês')}</option>
                </select>
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterContentType', 'Formato')}
                </label>
                <select
                  className={selectFieldClass}
                  value={outlierContentType}
                  onChange={(e) => setOutlierContentType(e.target.value as 'all' | 'video' | 'short')}
                >
                  <option value="all">{t('pages.channelDiscovery.outliersContentAll', 'Todos')}</option>
                  <option value="video">{t('pages.channelDiscovery.outliersContentVideo', 'Só vídeos longos')}</option>
                  <option value="short">{t('pages.channelDiscovery.outliersContentShort', 'Só Shorts')}</option>
                </select>
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterDurationMin', 'Duração mín. (min)')}
                </label>
                <Input
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  value={outlierDurationMinStr}
                  onChange={(e) => setOutlierDurationMinStr(sanitizeDecimalInput(e.target.value))}
                  placeholder={
                    outlierContentType === 'video'
                      ? t('pages.channelDiscovery.outliersDurationMinDefault', '1 (longos)')
                      : t('pages.channelDiscovery.outliersOptional', 'Opcional')
                  }
                />
              </div>
              <div>
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterDurationMax', 'Duração máx. (min)')}
                </label>
                <Input
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  value={outlierDurationMaxStr}
                  onChange={(e) => setOutlierDurationMaxStr(sanitizeDecimalInput(e.target.value))}
                  placeholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                />
              </div>
              <div className="sm:col-span-2 lg:col-span-1 xl:col-span-2">
                <label className="mb-2 block text-sm font-medium text-foreground">
                  {t('pages.channelDiscovery.outliersFilterRegion', 'País do canal')}
                </label>
                <select
                  className={selectFieldClass}
                  value={outlierRegion}
                  onChange={(e) => setOutlierRegion(e.target.value)}
                >
                  {YOUTUBE_REGION_ISO_CODES.map((code) => {
                    const cnt = indexCountryCounts[code];
                    const regionLabel = t(`regions.${code}`, code);
                    const countSuffix = cnt != null && cnt > 0 ? ` ${formatRegionIndexParen(cnt)}` : '';
                    return (
                      <option key={code} value={code}>
                        {code} - {regionLabel}
                        {countSuffix}
                      </option>
                    );
                  })}
                  <option value="">
                    {indexTotalVideos != null && indexTotalVideos >= 0
                      ? `${t('pages.channelDiscovery.outliersRegionAll', 'Todos (índice completo)')} ${formatRegionIndexParen(indexTotalVideos)}`
                      : t('pages.channelDiscovery.outliersRegionAll', 'Todos (índice completo)')}
                  </option>
                </select>
              </div>
            </div>
            <div className="flex items-start gap-2 pt-1">
              <input
                id="outlier-exclude-music"
                type="checkbox"
                className="mt-1 size-4 rounded border border-border bg-surface text-primary accent-primary"
                checked={outlierExcludeMusic}
                onChange={(e) => setOutlierExcludeMusic(e.target.checked)}
              />
              <label htmlFor="outlier-exclude-music" className="cursor-pointer text-sm text-foreground">
                {t(
                  'pages.channelDiscovery.outliersExcludeMusic',
                  'Excluir vídeos musicais (categoria Música e canais Topic)',
                )}
              </label>
            </div>
            <p className="text-xs text-muted-foreground">
              {t(
                'pages.channelDiscovery.outliersIndexCountExplanation',
                'O número entre parênteses é quantos vídeos existem nessa região no índice bruto. A lista abaixo aplica ainda os filtros desta secção (inscritos, views, multiplicador, período, formato, Z-score, excluir música), por isso o total de linhas costuma ser menor.',
              )}
            </p>
          </div>
        )}

        {activeTab === 'niches' && (
          <p className="text-sm text-muted-foreground">
            {t('pages.channelDiscovery.nichesFilterHint', 'Use os nichos abaixo ou o campo na secção seguinte; a busca por nicho não usa inscritos mín./máx. desta página.')}
          </p>
        )}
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

      {/* Outliers: resultados do índice persistido */}
      {activeTab === 'outliers' && outlierLoading && feedRows.length === 0 && !outlierError && (
        <div className="card-neon flex items-center justify-center gap-3 rounded-xl border bg-muted/20 p-10">
          <span className="size-6 animate-spin rounded-full border-2 border-brand border-t-transparent" />
          <span className="text-sm text-muted-foreground">
            {t('pages.channelDiscovery.outliersLoading', 'Carregando…')}
          </span>
        </div>
      )}

      {activeTab === 'outliers' &&
        !outlierLoading &&
        feedRows.length === 0 &&
        !outlierError && (
        <div className="card-neon rounded-xl border border-dashed border-border bg-muted/20 p-8 text-center">
          <h3 className="font-semibold text-foreground">
            {t('pages.channelDiscovery.feedEmptyTitle', 'Nenhum vídeo no índice com estes filtros')}
          </h3>
          <p className="mx-auto mt-2 max-w-lg text-sm text-muted-foreground">
            {t('pages.channelDiscovery.outliersEmptyBody', '')}
          </p>
        </div>
      )}

      {activeTab === 'outliers' && feedRows.length > 0 && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-foreground">
              {t('pages.channelDiscovery.outliersFoundCount', '{{count}} vídeos outlier').replace(
                '{{count}}',
                String(feedRows.length),
              )}
            </h2>
            <div className="text-sm text-foreground-subtle">
              {t(
                'pages.channelDiscovery.sortedByZAndMultiplier',
                'Ordenado por Z-score e multiplicador (cache)',
              )}
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {feedRows.map((hit) => {
              const ratioLive =
                hit.view_count != null &&
                hit.channel_sub_count != null &&
                hit.channel_sub_count > 0
                  ? hit.view_count / hit.channel_sub_count
                  : hit.outlier_ratio;
              const mult =
                ratioLive != null && Number.isFinite(ratioLive) ? ratioLive.toFixed(1) : null;
              const pill = mult
                ? t('pages.channelDiscovery.outliersMultiplier', '{{value}}× vs. inscritos').replace('{{value}}', mult)
                : t('pages.channelDiscovery.outliersNoRatio', 'Destaque');
              const thumb = youtubeVideoThumb(hit.video_id, hit.thumbnail_url);
              const viewsNum = hit.view_count ?? 0;
              return (
                <div
                  key={hit.video_id}
                  className="card-neon flex flex-col overflow-hidden rounded-xl border bg-surface-raised transition-all duration-300 hover:border-brand/40"
                >
                  <a
                    href={`${YOUTUBE_WATCH}${hit.video_id}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="relative block aspect-video w-full bg-muted"
                  >
                    <img
                      src={thumb}
                      alt={hit.title || 'Video'}
                      referrerPolicy="no-referrer"
                      className="h-full w-full object-cover"
                    />
                    <div className="absolute bottom-2 left-2 flex max-w-[calc(100%-1rem)] flex-wrap items-center gap-1">
                      <span className="rounded-md bg-brand px-2 py-0.5 text-xs font-semibold text-brand-foreground shadow">
                        {pill}
                      </span>
                      {hit.z_score != null && (
                        <ZScoreBadge
                          zScore={hit.z_score}
                          tooltip={t(
                            'pages.channelDiscovery.zScoreTooltip',
                            'Desvios padrão acima da média de views deste canal no índice TubeQuant (amostra dos vídeos em cache).',
                          )}
                        />
                      )}
                      {hit.video_format === 'short' && (
                        <span className="rounded-md bg-amber-600/90 px-2 py-0.5 text-xs font-semibold text-white shadow">
                          {t('pages.channelDiscovery.outliersFormatShort', 'Short')}
                        </span>
                      )}
                    </div>
                  </a>
                  <div className="flex flex-1 flex-col gap-2 p-3">
                    <a
                      href={`${YOUTUBE_WATCH}${hit.video_id}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="line-clamp-2 text-sm font-medium text-foreground hover:text-brand"
                    >
                      {hit.title || hit.video_id}
                    </a>
                    <div className="mt-auto flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
                      {hit.channel_id ? (
                        <a
                          href={`${YOUTUBE_CHANNEL}${hit.channel_id}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="truncate hover:text-brand"
                        >
                          {hit.channel_title || hit.channel_id}
                        </a>
                      ) : (
                        <span className="truncate">{hit.channel_title || '—'}</span>
                      )}
                      {hit.channel_sub_count != null && (
                        <span>· {formatNumber(hit.channel_sub_count)} insc.</span>
                      )}
                      <span>
                        · {formatNumber(viewsNum)} {t('pages.channelDiscovery.outliersViews', 'views')}
                      </span>
                      {hit.published_at ? (
                        <span>
                          ·{' '}
                          {new Date(hit.published_at).toLocaleDateString(localeTagForCounts(locale), {
                            day: '2-digit',
                            month: 'short',
                            year: 'numeric',
                          })}
                        </span>
                      ) : null}
                    </div>
                    {hit.baseline_sample_n != null &&
                      hit.baseline_mean_views != null && (
                        <p className="text-xs leading-snug text-muted-foreground">
                          {t(
                            'pages.channelDiscovery.feedChannelBaseline',
                            'Média de views no índice (canal): {{mean}} · n={{n}}',
                          )
                            .replace('{{mean}}', formatNumber(Math.round(hit.baseline_mean_views)))
                            .replace('{{n}}', String(hit.baseline_sample_n))}
                          {hit.baseline_std_views != null && hit.baseline_std_views > 0
                            ? ` · σ≈${formatNumber(Math.round(hit.baseline_std_views))}`
                            : ''}
                        </p>
                      )}
                    <div className="flex gap-2 pt-1">
                      <a
                        href={`${YOUTUBE_WATCH}${hit.video_id}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex h-8 flex-1 items-center justify-center gap-1 rounded-md border border-border bg-surface text-xs font-medium hover:bg-muted"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        {t('pages.channelDiscovery.outliersOpenVideo', 'Abrir vídeo')}
                      </a>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
          {feedHasMore ? (
            <div className="flex justify-center pt-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => void loadMoreDiscoveryFeed()}
                disabled={outlierLoadingMore || outlierLoading}
              >
                {outlierLoadingMore ? (
                  <span className="inline-flex items-center gap-2">
                    <span className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                    {t('pages.channelDiscovery.outliersLoadingMore', 'Carregando…')}
                  </span>
                ) : (
                  t('pages.channelDiscovery.outliersShowMore', 'Exibir mais')
                )}
              </Button>
            </div>
          ) : null}
        </div>
      )}

      {/* Results: busca de canais / nichos */}
      {activeTab !== 'outliers' && state.results.length > 0 && (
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

      {activeTab === 'outliers' && outlierLoading && (
        <div className="flex items-center justify-center py-12">
          <div className="text-center">
            <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-brand border-t-transparent" />
            <p className="mt-4 text-foreground-subtle">{t('pages.channelDiscovery.outliersLoading', 'Carregando outliers…')}</p>
          </div>
        </div>
      )}

      {activeTab !== 'outliers' && state.loading && (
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
