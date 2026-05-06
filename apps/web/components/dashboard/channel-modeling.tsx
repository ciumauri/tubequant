'use client';

import { useState, useEffect } from 'react';
import { Link } from '@/components/link';
import { useRouter } from 'next/navigation';
import { Users, Eye, BarChart3, Lock, Sparkles, Zap, Rocket } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { modelChannel, modelChannelStrategy, type ChannelModelResponse } from '@/lib/api/channels';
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

  const canUseChannelModel = CHANNEL_MODEL_PLANS.includes((user?.subscription_plan || 'starter').toLowerCase());

  useEffect(() => {
    const saved = loadSavedModelState();
    if (saved?.modelResult) {
      setModelUrl(saved.modelUrl);
      setModelResult(saved.modelResult);
      setModelError(null);
      setStrategyTitles(saved.strategyTitles ?? []);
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
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-brand/35 bg-brand/5 p-5">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <h3 className="text-sm font-semibold text-foreground">
                      {t('pages.channelDiscovery.createLaunchTitle', 'Criar lançamento a partir deste canal')}
                    </h3>
                    <p className="mt-1 text-sm text-foreground-subtle">
                      {t(
                        'pages.channelDiscovery.createLaunchDesc',
                        'Cria um lançamento em Meus Lançamentos, importa o canal no otimizador, sugere nicho/subnicho pelo Raio-X e pré-preenche a validação do Dia 1 (sem abrir o Gerador de Roteiro solto). Os roteiros ficam no fluxo do Meu Lançamento.',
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
  );
}
