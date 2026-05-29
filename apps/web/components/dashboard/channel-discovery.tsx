'use client';

import { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import { Search, SlidersHorizontal } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Link } from '@/components/link';
import { getDiscoveryTopOutliers, getDiscoveryIndexCountryCounts } from '@/lib/api/discovery';
import {
  getNiches,
  getSubnichesByNicheId,
  getOutlierFavorites,
  listLaunches,
  type SubnicheWithScore,
} from '@/lib/api/starter';
import { t } from '@/lib/i18n/translate';
import { toast } from '@/lib/utils/toast';
import { OutlierFeedCard, type OutlierFeedCardRow } from '@/components/dashboard/outlier-feed-card';
import {
  OutlierDiscoveryFiltersModal,
  OUTLIER_FILTER_DEFAULTS,
  categoryKeywordsFromSelection,
  type OutlierFiltersDraft,
  type OutlierAuthenticity,
  type OutlierRecency,
  type SystemNicheFilterOption,
} from '@/components/dashboard/outlier-discovery-filters-modal';
import { OutlierQuickFilters } from '@/components/dashboard/outlier-quick-filters';
import type { IndexedVideoSortBy } from '@/lib/api/discovery';
import {
  deleteSavedOutlierSearch,
  loadSavedOutlierSearches,
  saveOutlierSearch,
  type SavedOutlierSearch,
} from '@/lib/outlier-saved-searches';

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

/** Feed de outliers curados (índice global em SQL — sem busca live no YouTube nesta página). */
export function ChannelDiscovery() {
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
  const [outlierExcludeMusic, setOutlierExcludeMusic] = useState(
    OUTLIER_FILTER_DEFAULTS.excludeMusic,
  );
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

  const [indexCountryCounts, setIndexCountryCounts] = useState<Record<string, number>>({});
  const [indexTotalVideos, setIndexTotalVideos] = useState<number | null>(null);

  const [feedMinZStr, setFeedMinZStr] = useState(OUTLIER_FILTER_DEFAULTS.feedMinZ);
  const [feedDaysStr, setFeedDaysStr] = useState(OUTLIER_FILTER_DEFAULTS.feedDays);
  const [feedRows, setFeedRows] = useState<OutlierFeedCardRow[]>([]);
  const [feedHasMore, setFeedHasMore] = useState(false);
  const feedNextOffsetRef = useRef(0);

  const [nichesFromDb, setNichesFromDb] = useState<
    { niche: { id: string | number; name: string; category?: string }; subniches: SubnicheWithScore[] }[]
  >([]);
  const [nichesLoading, setNichesLoading] = useState(false);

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
    setSavedOutlierSearches(loadSavedOutlierSearches());
  }, [outlierFiltersOpen]);

  useEffect(() => {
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
  }, []);

  useEffect(() => {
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
            const id = typeof n.id === 'string' ? Number.parseInt(n.id, 10) : n.id;
            if (Number.isNaN(id)) return { niche: n, subniches: [] as SubnicheWithScore[] };
            try {
              const sub = await getSubnichesByNicheId(id, { limit: 20 });
              return { niche: n, subniches: sub.subniches || [] };
            } catch {
              return { niche: n, subniches: [] as SubnicheWithScore[] };
            }
          }),
        );
        if (!cancelled) setNichesFromDb(withSubniches);
      })
      .catch(() => {
        if (!cancelled) setNichesFromDb([]);
      })
      .finally(() => {
        if (!cancelled) setNichesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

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

  const patchOutlierContentType = useCallback((contentType: 'all' | 'video' | 'short') => {
    setOutlierContentType(contentType);
    setOutlierFilterDraft((d) => ({ ...d, contentType }));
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

    const minZRaw = feedMinZStr.trim();
    const minZ =
      minZRaw === '' ? NaN : Number.parseFloat(minZRaw.replace(',', '.'));
    const minZScore =
      minZRaw !== '' && Number.isFinite(minZ) && minZ >= 0 ? minZ : undefined;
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
      ...(minZScore !== undefined ? { min_z_score: minZScore } : {}),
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
      ...(f.excludeMusic ? { exclude_music: true } : {}),
      ...(f.languages.length > 0 ? { languages: f.languages } : {}),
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
        const res = await getDiscoveryTopOutliers({ ...base, offset });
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
          video_format: (it.video_format === 'short' ? 'short' : 'long') as 'short' | 'long',
          duration_seconds:
            it.duration_seconds != null && Number.isFinite(it.duration_seconds)
              ? it.duration_seconds
              : null,
          content_language: it.content_language ?? null,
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
              'Não foi possível carregar os vídeos. Tente novamente em instantes.',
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
    const ac = new AbortController();
    const timer = window.setTimeout(() => {
      void loadDiscoveryFeed(false, ac.signal);
    }, 250);
    return () => {
      window.clearTimeout(timer);
      ac.abort();
    };
  }, [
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
    outlierSortBy,
  ]);

  useEffect(() => {
    const onReload = () => void loadDiscoveryFeed();
    window.addEventListener('tubequant:reload-outlier-feed', onReload);
    return () => window.removeEventListener('tubequant:reload-outlier-feed', onReload);
  }, [loadDiscoveryFeed]);

  useEffect(() => {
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
  }, []);

  return (
    <div data-slot="channel-discovery" className="flex min-w-0 flex-col gap-6">
      {outlierError ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 dark:border-red-900/50 dark:bg-red-950/30">
          <div className="flex items-start gap-3">
            <div className="flex-1">
              <h3 className="text-sm font-medium text-red-800 dark:text-red-200">
                {t('pages.channelDiscovery.searchError', 'Erro na busca')}
              </h3>
              <p className="mt-1 text-sm text-red-700 dark:text-red-300">{outlierError}</p>
            </div>
            <button
              type="button"
              onClick={() => setOutlierError(null)}
              className="text-red-500 hover:text-red-700"
              aria-label={t('common.close', 'Fechar')}
            >
              ×
            </button>
          </div>
        </div>
      ) : null}

      <div className="card-neon rounded-xl border bg-surface-raised p-5 transition-all duration-300 hover:border-brand/30">
        <p className="text-sm text-muted-foreground">
          {t(
            'pages.channelDiscovery.outliersPageIntro',
            'Selecionamos os vídeos com melhor desempenho para você. Use os filtros para afinar por nicho, formato, período e muito mais.',
          )}
        </p>
        <p className="mt-2 text-xs text-muted-foreground">
          {t(
            'pages.channelDiscovery.outliersExplorerOptional',
            'Quer explorar outros assuntos ou termos de busca? Abra o',
          )}{' '}
          <Link href="/dashboard/video-explorer" className="font-medium text-brand hover:underline">
            {t('pages.channelDiscovery.outliersLinkExplorerShort', 'Explorador de vídeo')}
          </Link>
          .
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <div className="relative min-w-48 flex-1 basis-48">
            <Input
              className="pr-10"
              placeholder={t(
                'pages.channelDiscovery.filterSearchPlaceholder',
                'Busque um conceito, ideia ou palavra-chave de vídeo…',
              )}
              value={outlierQuery}
              onChange={(e) => setOutlierQuery(e.target.value)}
              aria-label={t('pages.channelDiscovery.outliersQuickSearch', 'Busca rápida')}
            />
            <Search
              className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden
            />
          </div>
          <OutlierQuickFilters
            contentType={outlierContentType}
            onChange={patchOutlierContentType}
            disabled={outlierLoading}
          />
          <Button type="button" variant="outline" onClick={openOutlierFiltersModal} className="shrink-0 gap-2">
            <SlidersHorizontal className="size-4" aria-hidden />
            {t('pages.channelDiscovery.outliersOpenFilters', 'Filtros')}
          </Button>
          <Button
            type="button"
            className="shrink-0"
            onClick={() => void loadDiscoveryFeed()}
            disabled={outlierLoading}
          >
            {outlierLoading ? (
              <span className="inline-flex items-center gap-2">
                <span className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                {t('pages.channelDiscovery.outliersLoading', 'Carregando…')}
              </span>
            ) : (
              t('pages.channelDiscovery.outliersReloadList', 'Recarregar lista')
            )}
          </Button>
        </div>

        <OutlierDiscoveryFiltersModal
          open={outlierFiltersOpen}
          onOpenChange={setOutlierFiltersOpen}
          draft={outlierFilterDraft}
          onDraftChange={setOutlierFilterDraft}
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

      {outlierLoading && feedRows.length === 0 && !outlierError ? (
        <div className="card-neon flex items-center justify-center gap-3 rounded-xl border bg-muted/20 p-10">
          <span className="size-6 animate-spin rounded-full border-2 border-brand border-t-transparent" />
          <span className="text-sm text-muted-foreground">
            {t('pages.channelDiscovery.outliersLoading', 'Carregando…')}
          </span>
        </div>
      ) : null}

      {!outlierLoading && feedRows.length === 0 && !outlierError ? (
        <div className="card-neon rounded-xl border border-dashed border-border bg-muted/20 p-8 text-center">
          <h3 className="font-semibold text-foreground">
            {t('pages.channelDiscovery.feedEmptyTitle', 'Nenhum vídeo no índice com estes filtros')}
          </h3>
          <p className="mx-auto mt-2 max-w-lg text-sm text-muted-foreground">
            {t(
              'pages.channelDiscovery.outliersEmptyBody',
              'Experimenta outros filtros ou «Qualquer data» no período de publicação.',
            )}
          </p>
        </div>
      ) : null}

      {feedRows.length > 0 ? (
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
                'Ordenado por desempenho excepcional',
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
      ) : null}
    </div>
  );
}
