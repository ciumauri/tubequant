'use client';

import { useState, useEffect, useMemo, useCallback } from 'react';
import { Link } from '@/components/link';
import { useRouter } from 'next/navigation';
import { Users, Eye, BarChart3, Lock, Sparkles, Zap, Rocket, DollarSign, Tags, MessagesSquare, Clapperboard } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  modelChannel,
  modelChannelStrategy,
  enrichChannelModelVideo,
  getChannelModelVideoComments,
  type ChannelModelResponse,
  type ChannelVideoEnrichResponse,
  type ChannelVideoCommentsResponse,
} from '@/lib/api/channels';
import { getEarningsEstimate, type ApiEarningsEstimateResponse } from '@/lib/api/advanced-features';
import { useAuth } from '@/lib/contexts/auth-context';
import { toast } from '@/lib/utils/toast';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { bootstrapLaunchFromChannelModel } from '@/lib/utils/bootstrap-launch-from-channel-model';
import { LaunchLimitError } from '@/lib/api/launch-limit-error';

const YOUTUBE_WATCH = 'https://www.youtube.com/watch?v=';
const DEFAULT_THUMB = (videoId: string) => `https://img.youtube.com/vi/${videoId}/mqdefault.jpg`;

const CHANNEL_MODEL_STORAGE_KEY = 'tubequant_channel_discovery_model_state';

function loadSavedModelState(): { modelUrl: string; modelResult: ChannelModelResponse; strategyTitles: string[] } | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(CHANNEL_MODEL_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as {
      modelUrl?: string;
      modelResult?: ChannelModelResponse;
      strategyTitles?: string[];
    };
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
      JSON.stringify({ modelUrl, modelResult, strategyTitles: strategyTitles ?? [] }),
    );
  } catch {
    // ignore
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

const CHANNEL_MODEL_PLANS = ['creator', 'pro', 'enterprise'];

function formatUsd(n: number) {
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(n);
}

function aggregateTagsFromVideos(videos: ChannelModelResponse['top_videos'], limit = 18) {
  const counts = new Map<string, number>();
  for (const v of videos) {
    for (const tag of v.tags || []) {
      const x = String(tag).trim().toLowerCase();
      if (x.length < 2) continue;
      counts.set(x, (counts.get(x) || 0) + 1);
    }
  }
  return [...counts.entries()]
    .map(([tag, count]) => ({ tag, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, limit);
}

function computePostingCadence(videos: ChannelModelResponse['top_videos']) {
  const dates: Date[] = [];
  for (const v of videos) {
    if (!v.published_at) continue;
    const d = new Date(v.published_at);
    if (!Number.isNaN(d.getTime())) dates.push(d);
  }
  if (dates.length < 3) return null;
  dates.sort((a, b) => b.getTime() - a.getTime());
  const newest = dates[0]!;
  const oldest = dates[dates.length - 1]!;
  const spanDays = Math.max(1, (newest.getTime() - oldest.getTime()) / 86400000);
  const perWeek = (dates.length / spanDays) * 7;
  const hourCounts = new Map<number, number>();
  for (const d of dates) {
    const h = d.getUTCHours();
    hourCounts.set(h, (hourCounts.get(h) || 0) + 1);
  }
  let peakHour = 0;
  let peakC = 0;
  for (const [h, c] of hourCounts) {
    if (c > peakC) {
      peakC = c;
      peakHour = h;
    }
  }
  return { perWeek, peakHourUtc: peakHour, sampleSize: dates.length };
}

function pacingLabelPt(label: string) {
  if (label === 'fast_cuts') return 'Cortes rápidos (legendas fragmentadas)';
  if (label === 'slow_paced') return 'Ritmo pausado';
  if (label === 'moderate') return 'Ritmo moderado';
  return label;
}

export function ChannelModeling() {
  useLocale();
  const router = useRouter();
  const { user } = useAuth();

  const [modelUrl, setModelUrl] = useState('');
  const [modelLoading, setModelLoading] = useState(false);
  const [modelResult, setModelResult] = useState<ChannelModelResponse | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);

  const [strategyLoading, setStrategyLoading] = useState(false);
  const [strategyTitles, setStrategyTitles] = useState<string[]>([]);
  const [createLaunchLoading, setCreateLaunchLoading] = useState(false);

  const [earningsEstimate, setEarningsEstimate] = useState<ApiEarningsEstimateResponse | null>(null);
  const [earningsLoading, setEarningsLoading] = useState(false);
  const [earningsError, setEarningsError] = useState<string | null>(null);

  const [enrichByVideoId, setEnrichByVideoId] = useState<Record<string, ChannelVideoEnrichResponse>>({});
  const [enrichLoadingId, setEnrichLoadingId] = useState<string | null>(null);
  const [commentsByVideoId, setCommentsByVideoId] = useState<Record<string, ChannelVideoCommentsResponse>>({});
  const [commentsLoadingId, setCommentsLoadingId] = useState<string | null>(null);

  const canUseChannelModel = CHANNEL_MODEL_PLANS.includes((user?.subscription_plan || 'starter').toLowerCase());

  const cadenceAndTags = useMemo(() => {
    if (!modelResult?.top_videos?.length) return { cadence: null as ReturnType<typeof computePostingCadence>, tags: [] as { tag: string; count: number }[] };
    const top = modelResult.top_videos.slice(0, Math.min(modelResult.top_videos.length, 15));
    return {
      cadence: computePostingCadence(top),
      tags: aggregateTagsFromVideos(modelResult.top_videos, 20),
    };
  }, [modelResult]);

  useEffect(() => {
    const saved = loadSavedModelState();
    if (saved?.modelResult) {
      setModelUrl(saved.modelUrl);
      setModelResult(saved.modelResult);
      setModelError(null);
      setStrategyTitles(saved.strategyTitles ?? []);
    }
  }, []);

  useEffect(() => {
    if (!canUseChannelModel || !modelResult?.channel_id) {
      setEarningsEstimate(null);
      setEarningsError(null);
      return;
    }
    let cancelled = false;
    setEarningsLoading(true);
    setEarningsError(null);
    getEarningsEstimate(modelResult.channel_id, undefined, 30)
      .then((data) => {
        if (!cancelled) setEarningsEstimate(data);
      })
      .catch((e) => {
        if (!cancelled) setEarningsError(e instanceof Error ? e.message : String(e));
      })
      .finally(() => {
        if (!cancelled) setEarningsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [canUseChannelModel, modelResult?.channel_id]);

  useEffect(() => {
    setEnrichByVideoId({});
    setCommentsByVideoId({});
  }, [modelResult?.channel_id]);

  const handleEnrichVideo = useCallback(async (videoId: string) => {
    setEnrichLoadingId(videoId);
    try {
      const data = await enrichChannelModelVideo(videoId, true);
      setEnrichByVideoId((prev) => ({ ...prev, [videoId]: data }));
      if (data.seo_error) {
        toast.warning(
          t('pages.channelModeling.seoPartial', 'SEO parcial ou indisponível'),
          { description: data.seo_error },
        );
      }
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setEnrichLoadingId(null);
    }
  }, [t]);

  const handleLoadComments = useCallback(async (videoId: string) => {
    setCommentsLoadingId(videoId);
    try {
      const data = await getChannelModelVideoComments(videoId);
      setCommentsByVideoId((prev) => ({ ...prev, [videoId]: data }));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setCommentsLoadingId(null);
    }
  }, []);

  const formatNumber = (num: number) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
    return num.toString();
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

  const handleCreateLaunchFromModel = async () => {
    if (!modelResult) return;
    setCreateLaunchLoading(true);
    try {
      const r = await bootstrapLaunchFromChannelModel(modelResult);
      const q = new URLSearchParams();
      q.set('launch_id', r.launchId);
      let nicheHint: string;
      if (!r.nicheMatched) {
        nicheHint = t(
          'pages.channelDiscovery.createLaunchNicheManual',
          'Escolha o nicho em Meu Lançamento se o sistema não encontrou correspondência automática.',
        );
      } else if (r.nicheMatchSource === 'opportunity_fallback' && r.nicheLabel) {
        nicheHint = t(
          'pages.channelDiscovery.createLaunchNicheOpportunity',
          'Pouca sobreposição de texto com o catálogo; aplicamos o nicho com melhor score de mercado: {{label}}. Ajuste no Meu Lançamento se preferir.',
        ).replace('{{label}}', r.nicheLabel);
      } else if (r.nicheLabel) {
        nicheHint = t('pages.channelDiscovery.createLaunchNicheMatched', 'Nicho sugerido: {{label}}.').replace(
          '{{label}}',
          r.nicheLabel,
        );
      } else {
        nicheHint = t(
          'pages.channelDiscovery.createLaunchNicheMatchedShort',
          'Nicho do catálogo aplicado ao lançamento.',
        );
      }
      toast.success(t('pages.channelDiscovery.createLaunchSuccess', 'Lançamento criado. Abrindo Meu Lançamento…'), {
        description: nicheHint,
        duration: 6000,
      });
      router.push(`/dashboard/my-launch?${q.toString()}`);
    } catch (e) {
      if (e instanceof LaunchLimitError) {
        toast.error(t('pages.channelDiscovery.createLaunchLimit', 'Limite de lançamentos do plano atingido.'), {
          description: t(
            'pages.channelDiscovery.createLaunchLimitDesc',
            'Arquive um lançamento antigo ou faça upgrade para criar outro slot.',
          ),
          duration: 7000,
        });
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
      const labels = modelResult.pillars
        .map((p: { topic_label?: string }) => (p.topic_label || '').trim())
        .filter(Boolean);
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

  return (
    <div data-slot="channel-modeling" className="flex min-w-0 flex-col gap-6">
      <p className="text-sm text-foreground-subtle">
        {t(
          'pages.channelModeling.intro',
          'Cole o link de um canal para gerar o Raio-X: pilares, tendência e ideias de títulos. Para buscar canais por palavra-chave, use Descoberta de Canais.',
        )}
      </p>

      {!canUseChannelModel ? (
        <div className="relative overflow-hidden rounded-xl border border-amber-500/30 bg-amber-500/5 p-8 text-center">
          <div className="absolute inset-0 bg-linear-to-b from-transparent to-black/5" />
          <div className="relative">
            <Lock className="mx-auto h-12 w-12 text-amber-500" />
            <h3 className="mt-4 text-lg font-semibold text-foreground">
              {t('pages.channelDiscovery.modelProOnly', 'Modelagem de Canal — plano Creator ou Pro')}
            </h3>
            <p className="mx-auto mt-2 max-w-md text-sm text-foreground-subtle">
              {t(
                'pages.channelDiscovery.modelProOnlyDesc',
                'Cole o link de um canal e receba o Raio-X: pilares de conteúdo, tendência e 5 ideias de títulos geradas por IA. Desbloqueie com o plano Creator ou Pro.',
              )}
            </p>
            <Button asChild className="mt-6">
              <Link href="/dashboard/billing">{t('pages.channelDiscovery.upgradeToUnlock', 'Fazer upgrade para desbloquear')}</Link>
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
                onChange={(e) => {
                  setModelUrl(e.target.value);
                  setModelError(null);
                }}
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
            {modelError && <p className="mt-2 text-sm text-destructive">{modelError}</p>}
          </div>

          {modelResult && (
            <div className="space-y-6">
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
                        {t('pages.channelDiscovery.modelVideosAnalyzed', '{{count}} vídeos analisados (últimos 6 meses)').replace(
                          '{{count}}',
                          String(modelResult.total_videos_analyzed),
                        )}
                      </p>
                      <span
                        className={cn(
                          'mt-2 inline-block rounded-full px-2.5 py-0.5 text-xs font-medium',
                          modelResult.trend === 'up' && 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400',
                          modelResult.trend === 'down' && 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400',
                          modelResult.trend === 'stable' && 'bg-muted text-muted-foreground',
                        )}
                      >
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
                          {modelResult.channel_subscriber_count != null ? formatNumber(modelResult.channel_subscriber_count) : '—'}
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
                          {modelResult.channel_video_count != null ? formatNumber(modelResult.channel_video_count) : '—'}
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
                          {modelResult.channel_view_count != null ? formatNumber(modelResult.channel_view_count) : '—'}
                        </p>
                      </div>
                    </div>
                    <Button
                      type="button"
                      className={cn(
                        'flex min-w-0 items-center justify-center gap-2 rounded-lg border border-border px-4 py-2.5',
                        'h-auto self-auto whitespace-nowrap text-sm font-semibold',
                        'bg-emerald-500 text-emerald-950 hover:bg-emerald-400',
                        'dark:bg-emerald-500 dark:text-emerald-950 dark:hover:bg-emerald-400',
                        'disabled:opacity-60 disabled:pointer-events-none',
                      )}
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
              </div>

              {(earningsLoading || earningsEstimate || earningsError) && (
                <div className="card-neon rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-5">
                  <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
                    <DollarSign className="h-4 w-4 text-emerald-500" />
                    {t('pages.channelModeling.earningsTitle', 'Viabilidade (estimativa automática)')}
                  </h3>
                  {earningsLoading && (
                    <p className="text-sm text-foreground-subtle">{t('pages.channelModeling.earningsLoading', 'A calcular RPM e ganhos…')}</p>
                  )}
                  {earningsError && !earningsLoading && (
                    <p className="text-sm text-destructive">{earningsError}</p>
                  )}
                  {earningsEstimate && !earningsLoading && (
                    <div className="grid gap-3 text-sm sm:grid-cols-2">
                      <div className="rounded-lg border border-border bg-surface-raised/80 p-3">
                        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">RPM (CPM est.)</p>
                        <p className="mt-1 tabular-nums text-foreground">
                          {formatUsd(earningsEstimate.cpm.min)} – {formatUsd(earningsEstimate.cpm.max)} · média{' '}
                          {formatUsd(earningsEstimate.cpm.avg)}
                          {earningsEstimate.cpm.country_code ? ` · ${earningsEstimate.cpm.country_code}` : ''}
                        </p>
                      </div>
                      <div className="rounded-lg border border-border bg-surface-raised/80 p-3">
                        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                          {t('pages.channelModeling.earningsMonthly', 'Ganhos mensais estimados (USD)')}
                        </p>
                        <p className="mt-1 tabular-nums text-foreground">
                          {formatUsd(earningsEstimate.earnings_monthly.min_usd)} – {formatUsd(earningsEstimate.earnings_monthly.max_usd)} · média{' '}
                          {formatUsd(earningsEstimate.earnings_monthly.avg_usd)}
                        </p>
                      </div>
                      <p className="sm:col-span-2 text-xs text-foreground-subtle">
                        {t('pages.channelModeling.earningsHint', 'Baseado no estimador do sistema; views mensais ~{{views}}. Confiança: {{conf}}.')
                          .replace('{{views}}', formatNumber(earningsEstimate.estimated_monthly_views))
                          .replace('{{conf}}', earningsEstimate.confidence)}
                      </p>
                    </div>
                  )}
                </div>
              )}

              {(cadenceAndTags.cadence || cadenceAndTags.tags.length > 0) && (
                <div className="grid gap-4 lg:grid-cols-2">
                  {cadenceAndTags.cadence && (
                    <div className="card-neon rounded-xl border bg-surface-raised p-5">
                      <h3 className="mb-2 text-sm font-semibold text-foreground">
                        {t('pages.channelModeling.cadenceTitle', 'Frequência e horário (amostra do Raio-X)')}
                      </h3>
                      <p className="text-sm text-foreground-subtle">
                        {t('pages.channelModeling.cadenceBody', '~{{perWeek}} publicações/semana (média nos top vídeos analisados). Pico mais comum: ~{{hour}}h UTC ({{n}} datas).')
                          .replace('{{perWeek}}', cadenceAndTags.cadence.perWeek.toFixed(1))
                          .replace('{{hour}}', String(cadenceAndTags.cadence.peakHourUtc))
                          .replace('{{n}}', String(cadenceAndTags.cadence.sampleSize))}
                      </p>
                    </div>
                  )}
                  {cadenceAndTags.tags.length > 0 && (
                    <div className="card-neon rounded-xl border bg-surface-raised p-5">
                      <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-foreground">
                        <Tags className="h-4 w-4 text-brand" />
                        {t('pages.channelModeling.tagsTitle', 'Tags e sinais de metadados (vídeos do Raio-X)')}
                      </h3>
                      <p className="mb-2 text-xs text-foreground-subtle">
                        {t('pages.channelModeling.tagsHint', 'Palavras-chave que o criador definiu nos vídeos analisados — úteis para alinhar descoberta e SEO.')}
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {cadenceAndTags.tags.map(({ tag, count }) => (
                          <span
                            key={tag}
                            className="rounded-md border border-border bg-muted/40 px-2 py-0.5 text-xs text-foreground"
                            title={`${count}×`}
                          >
                            {tag} <span className="text-muted-foreground">({count})</span>
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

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
                          <span className="mr-2" aria-hidden>
                            🤖
                          </span>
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
                          <li
                            key={i}
                            className="flex flex-col gap-1 rounded border border-amber-500/20 bg-surface px-2 py-1.5 text-sm sm:flex-row sm:items-center sm:justify-between"
                          >
                            <span className="min-w-0 truncate text-foreground">{title}</span>
                            <p className="shrink-0 text-xs text-foreground-subtle">
                              {t(
                                'pages.channelDiscovery.titleUseInLaunch',
                                'Use no Meu Lançamento (Dias 9–18), não no gerador solto.',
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
                      <li
                        key={i}
                        className="flex flex-col gap-1 rounded-lg border border-amber-500/20 bg-surface px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <span className="text-sm text-foreground">{title}</span>
                        <p className="text-xs text-foreground-subtle">
                          {t(
                            'pages.channelDiscovery.titleUseInLaunch',
                            'Use no Meu Lançamento (Dias 9–18), não no gerador solto.',
                          )}
                        </p>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {modelResult.top_videos.length > 0 &&
                (() => {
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
                          const thumb =
                            (v as { thumbnail_url?: string; published_at?: string }).thumbnail_url ||
                            DEFAULT_THUMB(v.id);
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
                                <div className="relative aspect-video w-full shrink-0 bg-muted">
                                  <img src={thumb} alt="" referrerPolicy="no-referrer" className="h-full w-full object-cover" />
                                  {is2xAbove && (
                                    <span
                                      className={cn(
                                        'absolute left-2 top-2 flex items-center gap-0.5 rounded px-1.5 py-0.5 text-xs font-medium',
                                        'bg-amber-500/90 text-white shadow',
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
                                      {formatNumber(v.view_count)}{' '}
                                      {t('pages.channelDiscovery.viewsLabel', 'visualizações')}
                                    </span>
                                    {publishedAgo && (
                                      <span className="text-xs text-muted-foreground">• {publishedAgo}</span>
                                    )}
                                  </div>
                                </div>
                              </a>
                              <div className="flex flex-col gap-1.5 border-t border-border p-2">
                                <div className="flex gap-1">
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    className="h-8 flex-1 gap-1 text-[11px]"
                                    disabled={enrichLoadingId === v.id}
                                    onClick={() => void handleEnrichVideo(v.id)}
                                  >
                                    {enrichLoadingId === v.id ? (
                                      <span className="size-3 animate-spin rounded-full border-2 border-current border-t-transparent" />
                                    ) : (
                                      <Clapperboard className="size-3 shrink-0" />
                                    )}
                                    {t('pages.channelModeling.enrichCta', 'SEO + ritmo')}
                                  </Button>
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    className="h-8 flex-1 gap-1 text-[11px]"
                                    disabled={commentsLoadingId === v.id}
                                    onClick={() => void handleLoadComments(v.id)}
                                  >
                                    {commentsLoadingId === v.id ? (
                                      <span className="size-3 animate-spin rounded-full border-2 border-current border-t-transparent" />
                                    ) : (
                                      <MessagesSquare className="size-3 shrink-0" />
                                    )}
                                    {t('pages.channelModeling.commentsCta', 'Comunidade')}
                                  </Button>
                                </div>
                                {enrichByVideoId[v.id] && (
                                  <div className="rounded-md border border-border bg-muted/30 p-2 text-left text-[11px] leading-snug text-foreground-subtle">
                                    {(() => {
                                      const en = enrichByVideoId[v.id]!;
                                      if (!en.transcript_available) {
                                        return <p className="text-destructive">{en.transcript_error || '—'}</p>;
                                      }
                                      const st = en.structure;
                                      const seo = en.seo;
                                      const tagList =
                                        seo?.tags
                                          ?.split(/[,;]/)
                                          .map((s) => s.trim())
                                          .filter(Boolean) ?? [];
                                      return (
                                        <div className="space-y-2 text-foreground">
                                          {st && (
                                            <div>
                                              <p className="font-semibold text-foreground">
                                                {t('pages.channelModeling.structureTitle', 'Roteiro / ritmo (legendas)')}
                                              </p>
                                              <p>
                                                {pacingLabelPt(st.pacing_label)} · {st.segments_per_minute}{' '}
                                                {t('pages.channelModeling.segmentsPerMin', 'segmentos/min')} ·{' '}
                                                {t('pages.channelModeling.hookRatio', 'densidade no gancho (~{{s}}s): {{pct}}%')
                                                  .replace('{{s}}', String(Math.round(st.hook_window_sec)))
                                                  .replace('{{pct}}', (st.words_in_hook_ratio * 100).toFixed(1))}
                                              </p>
                                              <ul className="mt-1 list-inside list-disc space-y-0.5 text-[10px] text-foreground-subtle">
                                                {st.hints.map((h, i) => (
                                                  <li key={i}>{h}</li>
                                                ))}
                                              </ul>
                                            </div>
                                          )}
                                          {seo?.success && (
                                            <div>
                                              <p className="font-semibold text-foreground">
                                                {t('pages.channelModeling.seoFromTranscript', 'SEO Extractor (transcrição)')}
                                              </p>
                                              <p>
                                                <span className="text-muted-foreground">KW:</span> {seo.primary_keyword}
                                              </p>
                                              {tagList.length > 0 && (
                                                <p className="mt-0.5">
                                                  <span className="text-muted-foreground">Tags:</span>{' '}
                                                  {tagList.slice(0, 12).join(' · ')}
                                                  {tagList.length > 12 ? '…' : ''}
                                                </p>
                                              )}
                                              {seo.viral_titles?.length ? (
                                                <ul className="mt-1 list-inside list-decimal text-[10px] text-foreground-subtle">
                                                  {seo.viral_titles.slice(0, 3).map((x, i) => (
                                                    <li key={i}>{x}</li>
                                                  ))}
                                                </ul>
                                              ) : null}
                                            </div>
                                          )}
                                          {en.seo_error && !seo?.success && (
                                            <p className="text-amber-600 dark:text-amber-400">{en.seo_error}</p>
                                          )}
                                        </div>
                                      );
                                    })()}
                                  </div>
                                )}
                                {commentsByVideoId[v.id] && (
                                  <div className="max-h-40 overflow-y-auto rounded-md border border-border bg-muted/20 p-2 text-[10px] leading-snug">
                                    <p className="mb-1 font-semibold text-foreground">
                                      {t('pages.channelModeling.commentsTitle', 'Pedidos e temas nos comentários (amostra)')}
                                    </p>
                                    {commentsByVideoId[v.id]!.unavailable_reason ? (
                                      <p className="text-foreground-subtle">{commentsByVideoId[v.id]!.unavailable_reason}</p>
                                    ) : (
                                      <ul className="space-y-1.5">
                                        {commentsByVideoId[v.id]!.items.slice(0, 12).map((c, i) => (
                                          <li key={i} className="border-b border-border/50 pb-1 last:border-0">
                                            <span className="text-muted-foreground">{c.author ? `${c.author}: ` : ''}</span>
                                            {c.text}
                                          </li>
                                        ))}
                                      </ul>
                                    )}
                                  </div>
                                )}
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
  );
}
