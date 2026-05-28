'use client';

import { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import { Search, TrendingUp, Globe, BarChart3, Users, Eye, ExternalLink, Zap, SlidersHorizontal } from 'lucide-react';

import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Link } from '@/components/link';
import { searchChannels, getRecommendations, getDiscoveryTopOutliers, getDiscoveryIndexCountryCounts } from '@/lib/api/discovery';
import {
  getNiches,
  getSubnichesByNicheId,
  getOutlierFavorites,
  listLaunches,
  type NicheWithScore,
  type SubnicheWithScore,
} from '@/lib/api/starter';
import { addChannel, analyzeChannel, listChannels } from '@/lib/api/channels';
import { useDiscovery } from '@/contexts/DiscoveryContext';
import { useAuth } from '@/lib/contexts/auth-context';
import { toast } from '@/lib/utils/toast';
import { autoCategorizeChannel } from '@/lib/utils/category-auto';
import { translateNicheName } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage';
import { OutlierFeedCard, type OutlierFeedCardRow } from '@/components/dashboard/outlier-feed-card';
import {
  OutlierDiscoveryFiltersModal,
  OUTLIER_FILTER_DEFAULTS,
  categoryKeywordsFromSelection,
  countActiveOutlierFilters,
  type OutlierFiltersDraft,
  type OutlierAuthenticity,
  type OutlierRecency,
  type SystemNicheFilterOption,
} from '@/components/dashboard/outlier-discovery-filters-modal';
import type { IndexedVideoSortBy } from '@/lib/api/discovery';
import {
  deleteSavedOutlierSearch,
  loadSavedOutlierSearches,
  saveOutlierSearch,
  type SavedOutlierSearch,
} from '@/lib/outlier-saved-searches';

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

/** Valores iniciais da aba Outliers: formulário já preenchido ao abrir. */
const OUTLIER_FORM_DEFAULTS = {
  minChannelSubs: OUTLIER_FILTER_DEFAULTS.minSubs,
  maxChannelSubsStr: OUTLIER_FILTER_DEFAULTS.maxSubs,
  minVideoViewsStr: OUTLIER_FILTER_DEFAULTS.viewsMin,
  maxVideoViewsStr: OUTLIER_FILTER_DEFAULTS.viewsMax,
  minMultiplierStr: OUTLIER_FILTER_DEFAULTS.multMin,
  maxMultiplierStr: OUTLIER_FILTER_DEFAULTS.multMax,
  recency: OUTLIER_FILTER_DEFAULTS.recency,
} as const;

function snapshotOutlierFiltersFromState(state: {
  outlierSortBy: IndexedVideoSortBy;
  outlierSearchBy: 'topic' | 'title_pattern';
  outlierMinSubs: number;
  outlierMaxSubs: string;
  outlierViewsMin: string;
  outlierViewsMax: string;
  outlierMultMin: string;
  outlierMultMax: string;
  feedMinZStr: string;
  feedDaysStr: string;
  outlierRecency: OutlierRecency;
  outlierContentType: 'all' | 'video' | 'short';
  outlierDurationMinStr: string;
  outlierDurationMaxStr: string;
  outlierRegion: string;
  outlierExcludeMusic: boolean;
  outlierMonetizationOnly: boolean;
  outlierFacelessOnly: boolean;
  outlierRevenueFrom: string;
  outlierRevenueTo: string;
  outlierRpmFrom: string;
  outlierRpmTo: string;
  outlierLanguages: string[];
  outlierAuthenticity: OutlierAuthenticity;
  outlierExcludeKeywords: string;
  outlierSelectedCategories: string[];
}): OutlierFiltersDraft {
  return {
    sortBy: state.outlierSortBy,
    searchBy: state.outlierSearchBy,
    minSubs: state.outlierMinSubs,
    maxSubs: state.outlierMaxSubs,
    viewsMin: state.outlierViewsMin,
    viewsMax: state.outlierViewsMax,
    multMin: state.outlierMultMin,
    multMax: state.outlierMultMax,
    feedMinZ: state.feedMinZStr,
    feedDays: state.feedDaysStr,
    recency: state.outlierRecency,
    contentType: state.outlierContentType,
    durationMin: state.outlierDurationMinStr,
    durationMax: state.outlierDurationMaxStr,
    region: state.outlierRegion,
    excludeMusic: state.outlierExcludeMusic,
    monetizationOnly: state.outlierMonetizationOnly,
    facelessOnly: state.outlierFacelessOnly,
    revenueFrom: state.outlierRevenueFrom,
    revenueTo: state.outlierRevenueTo,
    rpmFrom: state.outlierRpmFrom,
    rpmTo: state.outlierRpmTo,
    languages: state.outlierLanguages,
    authenticity: state.outlierAuthenticity,
    excludeKeywords: state.outlierExcludeKeywords,
    selectedCategories: state.outlierSelectedCategories,
  };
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
  const [outlierSortBy, setOutlierSortBy] = useState<IndexedVideoSortBy>(OUTLIER_FILTER_DEFAULTS.sortBy);
  const [outlierSearchBy, setOutlierSearchBy] = useState<'topic' | 'title_pattern'>(
    OUTLIER_FILTER_DEFAULTS.searchBy,
  );
  const [outlierMonetizationOnly, setOutlierMonetizationOnly] = useState(
    OUTLIER_FILTER_DEFAULTS.monetizationOnly,
  );
  const [outlierFacelessOnly, setOutlierFacelessOnly] = useState(OUTLIER_FILTER_DEFAULTS.facelessOnly);
  const [outlierRevenueFrom, setOutlierRevenueFrom] = useState(OUTLIER_FILTER_DEFAULTS.revenueFrom);
  const [outlierRevenueTo, setOutlierRevenueTo] = useState(OUTLIER_FILTER_DEFAULTS.revenueTo);
  const [outlierRpmFrom, setOutlierRpmFrom] = useState(OUTLIER_FILTER_DEFAULTS.rpmFrom);
  const [outlierRpmTo, setOutlierRpmTo] = useState(OUTLIER_FILTER_DEFAULTS.rpmTo);
  const [outlierLanguages, setOutlierLanguages] = useState<string[]>(OUTLIER_FILTER_DEFAULTS.languages);
  const [outlierAuthenticity, setOutlierAuthenticity] = useState<OutlierAuthenticity>(
    OUTLIER_FILTER_DEFAULTS.authenticity,
  );
  const [outlierExcludeKeywords, setOutlierExcludeKeywords] = useState(
    OUTLIER_FILTER_DEFAULTS.excludeKeywords,
  );
  const [outlierSelectedCategories, setOutlierSelectedCategories] = useState<string[]>(
    OUTLIER_FILTER_DEFAULTS.selectedCategories,
  );
  const [savedOutlierSearches, setSavedOutlierSearches] = useState<SavedOutlierSearch[]>([]);
  const [outlierLaunchId, setOutlierLaunchId] = useState('');
  const [favoritedVideoIds, setFavoritedVideoIds] = useState<Set<string>>(() => new Set());
  const [outlierFiltersOpen, setOutlierFiltersOpen] = useState(false);
  const [outlierFilterDraft, setOutlierFilterDraft] = useState<OutlierFiltersDraft>(
    OUTLIER_FILTER_DEFAULTS,
  );

  /** Contagens no índice persistido por ISO (badges no select Região). */
  const [indexCountryCounts, setIndexCountryCounts] = useState<Record<string, number>>({});
  const [indexTotalVideos, setIndexTotalVideos] = useState<number | null>(null);

  const [feedMinZStr, setFeedMinZStr] = useState('');
  const [feedDaysStr, setFeedDaysStr] = useState('');
  const [feedRows, setFeedRows] = useState<OutlierFeedCardRow[]>([]);
  const [feedHasMore, setFeedHasMore] = useState(false);
  const feedNextOffsetRef = useRef(0);

  const outlierFiltersRef = useRef<OutlierFiltersDraft>(OUTLIER_FILTER_DEFAULTS);
  outlierFiltersRef.current = snapshotOutlierFiltersFromState({
    outlierSortBy,
    outlierSearchBy,
    outlierMinSubs,
    outlierMaxSubs,
    outlierViewsMin,
    outlierViewsMax,
    outlierMultMin,
    outlierMultMax,
    feedMinZStr,
    feedDaysStr,
    outlierRecency,
    outlierContentType,
    outlierDurationMinStr,
    outlierDurationMaxStr,
    outlierRegion,
    outlierExcludeMusic,
    outlierMonetizationOnly,
    outlierFacelessOnly,
    outlierRevenueFrom,
    outlierRevenueTo,
    outlierRpmFrom,
    outlierRpmTo,
    outlierLanguages,
    outlierAuthenticity,
    outlierExcludeKeywords,
    outlierSelectedCategories,
  });

  const activeOutlierFilterCount = countActiveOutlierFilters(outlierFiltersRef.current);

  useEffect(() => {
    if (activeTab === 'outliers') setSavedOutlierSearches(loadSavedOutlierSearches());
  }, [activeTab, outlierFiltersOpen]);

  useEffect(() => {
    if (activeTab !== 'outliers') return;
    let cancelled = false;
    listLaunches()
      .then((res) => {
        if (cancelled) return;
        const active = res.launches?.find((l) => l.is_active) ?? res.launches?.[0];
        const id = active?.id != null ? String(active.id) : '';
        setOutlierLaunchId(id);
        if (!id) {
          setFavoritedVideoIds(new Set());
          return;
        }
        return getOutlierFavorites(id).then((videos) => {
          if (!cancelled) {
            setFavoritedVideoIds(new Set(videos.map((v) => v.video_id)));
          }
        });
      })
      .catch(() => {
        if (!cancelled) {
          setOutlierLaunchId('');
          setFavoritedVideoIds(new Set());
        }
      });
    return () => {
      cancelled = true;
    };
  }, [activeTab]);

  const applyOutlierFilterDraft = useCallback((d: OutlierFiltersDraft) => {
    setOutlierSortBy(d.sortBy);
    setOutlierSearchBy(d.searchBy);
    setOutlierMinSubs(d.minSubs);
    setOutlierMaxSubs(d.maxSubs);
    setOutlierViewsMin(d.viewsMin);
    setOutlierViewsMax(d.viewsMax);
    setOutlierMultMin(d.multMin);
    setOutlierMultMax(d.multMax);
    setFeedMinZStr(d.feedMinZ);
    setFeedDaysStr(d.feedDays);
    setOutlierRecency(d.recency);
    setOutlierContentType(d.contentType);
    setOutlierDurationMinStr(d.durationMin);
    setOutlierDurationMaxStr(d.durationMax);
    setOutlierRegion(d.region);
    setOutlierExcludeMusic(d.excludeMusic);
    setOutlierMonetizationOnly(d.monetizationOnly);
    setOutlierFacelessOnly(d.facelessOnly);
    setOutlierRevenueFrom(d.revenueFrom);
    setOutlierRevenueTo(d.revenueTo);
    setOutlierRpmFrom(d.rpmFrom);
    setOutlierRpmTo(d.rpmTo);
    setOutlierLanguages(d.languages);
    setOutlierAuthenticity(d.authenticity);
    setOutlierExcludeKeywords(d.excludeKeywords);
    setOutlierSelectedCategories(d.selectedCategories);
  }, []);

  const openOutlierFiltersModal = useCallback(() => {
    setOutlierFilterDraft({ ...outlierFiltersRef.current });
    setOutlierFiltersOpen(true);
  }, []);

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

    const revFrom =
      f.revenueFrom.trim() === '' ? NaN : Number.parseFloat(f.revenueFrom.replace(',', '.'));
    const revTo =
      f.revenueTo.trim() === '' ? NaN : Number.parseFloat(f.revenueTo.replace(',', '.'));
    const rpmFromNum =
      f.rpmFrom.trim() === '' ? NaN : Number.parseFloat(f.rpmFrom.replace(',', '.'));
    const rpmToNum = f.rpmTo.trim() === '' ? NaN : Number.parseFloat(f.rpmTo.replace(',', '.'));
    const excludeKw = f.excludeKeywords
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    const catKw = categoryKeywordsFromSelection(f.selectedCategories, systemNichesRef.current);

    return {
      min_z_score: minZScore,
      days_ago: publishedWithinDays,
      discovered_within_days: discoveredWithinDays ?? undefined,
      q: outlierQuery.trim() || undefined,
      sort_by: f.sortBy,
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
      monetization: f.monetizationOnly ? true : undefined,
      faceless_only: f.facelessOnly ? true : undefined,
      revenue_from: Number.isFinite(revFrom) && revFrom > 0 ? revFrom : undefined,
      revenue_to: Number.isFinite(revTo) && revTo > 0 ? revTo : undefined,
      rpm_from: Number.isFinite(rpmFromNum) && rpmFromNum > 0 ? rpmFromNum : undefined,
      rpm_to: Number.isFinite(rpmToNum) && rpmToNum > 0 ? rpmToNum : undefined,
      authenticity: f.authenticity !== 'all' ? f.authenticity : undefined,
      exclude_niche: excludeKw.length > 0 ? excludeKw : undefined,
      include_category_keyword: catKw.length > 0 ? catKw : undefined,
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
    const onReload = () => void loadDiscoveryFeed();
    window.addEventListener('tubequant:reload-outlier-feed', onReload);
    return () => window.removeEventListener('tubequant:reload-outlier-feed', onReload);
  }, [activeTab, loadDiscoveryFeed]);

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

  const systemNichesForFilter = useMemo<SystemNicheFilterOption[]>(
    () =>
      nichesFromDb.map(({ niche, subniches }) => ({
        id: String(niche.id),
        name: niche.name,
        category: niche.category,
        subnicheNames: subniches.map((s) => s.name),
      })),
    [nichesFromDb],
  );

  const systemNichesRef = useRef<SystemNicheFilterOption[]>([]);
  systemNichesRef.current = systemNichesForFilter;

  useEffect(() => {
    if (activeTab !== 'niches' && activeTab !== 'outliers') return;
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
            {!isAdmin ? (
              <p className="text-sm text-muted-foreground">
                {t(
                  'pages.channelDiscovery.outliersUserHint',
                  'Vídeos novos entram no índice quando você busca no',
                )}{' '}
                <Link href="/dashboard/video-explorer" className="font-medium text-brand hover:underline">
                  {t('pages.channelDiscovery.outliersLinkExplorerShort', 'Explorador de vídeo')}
                </Link>
                {t(
                  'pages.channelDiscovery.outliersUserHintSuffix',
                  '. «Recarregar lista» só atualiza a leitura do que já está salvo.',
                )}
              </p>
            ) : null}
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={openOutlierFiltersModal}
                className="gap-2"
              >
                <SlidersHorizontal className="size-4" aria-hidden />
                {t('pages.channelDiscovery.outliersOpenFilters', 'Filtros e busca')}
                {activeOutlierFilterCount > 0 || outlierQuery.trim() ? (
                  <span className="rounded-full bg-brand px-2 py-0.5 text-xs font-semibold text-brand-foreground">
                    {activeOutlierFilterCount + (outlierQuery.trim() ? 1 : 0)}
                  </span>
                ) : null}
              </Button>
              <Button type="button" onClick={() => void loadDiscoveryFeed()} disabled={outlierLoading}>
                {outlierLoading ? (
                  <span className="inline-flex items-center gap-2">
                    <span className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                    {t('pages.channelDiscovery.outliersLoading', 'Carregando…')}
                  </span>
                ) : (
                  t('pages.channelDiscovery.outliersReloadList', 'Recarregar lista')
                )}
              </Button>
              {outlierQuery.trim() ? (
                <span className="text-xs text-muted-foreground">
                  {t('pages.channelDiscovery.outliersActiveQuery', 'Busca:')}{' '}
                  <strong className="text-foreground">{outlierQuery.trim()}</strong>
                </span>
              ) : null}
            </div>
            <p className="text-xs text-muted-foreground">
              {t(
                'pages.channelDiscovery.outliersToolbarHint',
                'Abra Filtros e busca para palavra-chave, monetização, faceless, categorias, RPM/receita e buscas salvas.',
              )}
            </p>

            <OutlierDiscoveryFiltersModal
              open={outlierFiltersOpen}
              onOpenChange={setOutlierFiltersOpen}
              draft={outlierFilterDraft}
              onDraftChange={setOutlierFilterDraft}
              query={outlierQuery}
              onQueryChange={setOutlierQuery}
              loading={outlierLoading}
              indexCountryCounts={indexCountryCounts}
              indexTotalVideos={indexTotalVideos}
              savedSearches={savedOutlierSearches}
              onLoadSaved={(entry) => {
                applyOutlierFilterDraft(entry.filters);
                setOutlierFilterDraft(entry.filters);
                setOutlierQuery(entry.query);
              }}
              onDeleteSaved={(id) => {
                deleteSavedOutlierSearch(id);
                setSavedOutlierSearches(loadSavedOutlierSearches());
              }}
              onClearAll={() => {
                setOutlierFilterDraft({ ...OUTLIER_FILTER_DEFAULTS });
                setOutlierQuery('');
              }}
              onSaveSearch={() => {
                const name =
                  outlierQuery.trim() ||
                  t('pages.channelDiscovery.filterSavedDefaultName', 'Busca sem título');
                saveOutlierSearch({
                  name: name.slice(0, 80),
                  query: outlierQuery.trim(),
                  filters: outlierFilterDraft,
                });
                setSavedOutlierSearches(loadSavedOutlierSearches());
                toast.success(
                  t('pages.channelDiscovery.filterSavedToast', 'Busca salva na aba Salvas.'),
                );
              }}
              systemNiches={systemNichesForFilter}
              nichesLoading={nichesLoading}
              onApply={() => {
                applyOutlierFilterDraft(outlierFilterDraft);
                setOutlierFiltersOpen(false);
                void loadDiscoveryFeed();
              }}
            />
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
            {feedRows.map((hit) => (
              <OutlierFeedCard
                key={hit.video_id}
                hit={hit}
                launchId={outlierLaunchId || undefined}
                initialFavorited={favoritedVideoIds.has(hit.video_id)}
                onFavoriteChange={(videoId, favorited) => {
                  setFavoritedVideoIds((prev) => {
                    const next = new Set(prev);
                    if (favorited) next.add(videoId);
                    else next.delete(videoId);
                    return next;
                  });
                }}
              />
            ))}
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
