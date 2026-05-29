'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Bookmark,
  Bot,
  Download,
  Lightbulb,
  Loader2,
  MoreVertical,
  RefreshCw,
  Search,
  Sparkles,
  AlertCircle,
} from 'lucide-react';
import { Link } from '@/components/link';

import { cn } from '@/lib/utils';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { toast } from '@/lib/utils/toast';
import { toggleOutlierFavorite, type OutlierFavoriteItem } from '@/lib/api/starter';
import {
  channelDisplayHandle,
  estimateRevenueBadge,
  formatOutlierCompactNumber,
  formatPublishedRelative,
  formatSubscribersCount,
  formatContentLanguageLabel,
  formatVideoDuration,
  multiplierPillClass,
} from '@/lib/utils/outlier-card-format';

const YOUTUBE_WATCH = 'https://www.youtube.com/watch?v=';
const YOUTUBE_CHANNEL = 'https://www.youtube.com/channel/';

export type OutlierFeedCardRow = {
  video_id: string;
  title: string | null;
  thumbnail_url: string | null;
  channel_id: string | null;
  channel_title: string | null;
  view_count: number | null;
  outlier_ratio: number | null;
  channel_sub_count: number | null;
  z_score: number | null;
  baseline_mean_views: number | null;
  baseline_std_views: number | null;
  baseline_sample_n: number | null;
  published_at: string | null;
  video_format: 'short' | 'long';
  duration_seconds: number | null;
  content_language?: string | null;
};

function youtubeVideoThumb(videoId: string, thumbnailUrl: string | null) {
  if (thumbnailUrl?.startsWith('http')) return thumbnailUrl;
  return `https://i.ytimg.com/vi/${videoId}/mqdefault.jpg`;
}

function downloadThumbnail(url: string, videoId: string) {
  const link = document.createElement('a');
  link.href = url;
  link.download = `thumb-${videoId}.jpg`;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

type OutlierFeedCardProps = {
  hit: OutlierFeedCardRow;
  launchId?: string;
  initialFavorited?: boolean;
  onFavoriteChange?: (videoId: string, favorited: boolean, item?: OutlierFavoriteItem) => void;
};

export function OutlierFeedCard({
  hit,
  launchId,
  initialFavorited = false,
  onFavoriteChange,
}: OutlierFeedCardProps) {
  const { locale } = useLocale();
  const [menuOpen, setMenuOpen] = useState(false);
  const [favLoading, setFavLoading] = useState(false);
  const [isFavorited, setIsFavorited] = useState(initialFavorited);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setIsFavorited(initialFavorited);
  }, [initialFavorited, hit.video_id]);

  useEffect(() => {
    if (!menuOpen) return;
    const onDoc = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, [menuOpen]);

  const viewsNum = hit.view_count ?? 0;
  const avgViews = hit.baseline_mean_views ?? null;
  const mult =
    hit.outlier_ratio != null && Number.isFinite(hit.outlier_ratio)
      ? hit.outlier_ratio
      : hit.view_count != null && avgViews != null && avgViews > 0
        ? hit.view_count / avgViews
        : hit.view_count != null && hit.channel_sub_count != null && hit.channel_sub_count > 0
          ? hit.view_count / hit.channel_sub_count
          : null;
  const multLabel = mult != null ? `${mult.toFixed(1)}x` : null;
  const thumb = youtubeVideoThumb(hit.video_id, hit.thumbnail_url);
  const duration = formatVideoDuration(hit.duration_seconds);
  const languageLabel = formatContentLanguageLabel(hit.content_language);
  const revenue = estimateRevenueBadge(viewsNum);
  const publishedRel = formatPublishedRelative(hit.published_at, locale);
  const handle = channelDisplayHandle(hit.channel_title, hit.channel_id);

  const viewsCompact = formatOutlierCompactNumber(viewsNum);
  const avgCompact = avgViews != null && avgViews > 0 ? formatOutlierCompactNumber(avgViews) : null;

  const explorerSearchQ = encodeURIComponent((hit.title || hit.channel_title || '').slice(0, 80));
  const modelarHref = launchId
    ? `/dashboard/my-launch?launch_id=${launchId}&reference_video_id=${hit.video_id}&reference_video_title=${encodeURIComponent(hit.title ?? '')}`
    : `/dashboard/my-launch?reference_video_id=${hit.video_id}&reference_video_title=${encodeURIComponent(hit.title ?? '')}`;

  const handleFavorite = useCallback(
    async (e: React.MouseEvent) => {
      e.preventDefault();
      e.stopPropagation();
      if (!launchId) {
        toast.info(
          t('pages.channelDiscovery.outlierFavNoLaunch', 'Crie ou abra um lançamento em Meu Lançamento para favoritar.'),
        );
        return;
      }
      if (favLoading) return;
      setFavLoading(true);
      try {
        const res = await toggleOutlierFavorite(launchId, hit.video_id, {
          title: hit.title,
          thumbnail_url: hit.thumbnail_url,
          channel_title: hit.channel_title,
          view_count_text: viewsNum > 0 ? `${viewsCompact} views` : null,
          published_time_text: publishedRel,
        });
        setIsFavorited(res.is_favorited);
        const item: OutlierFavoriteItem = {
          video_id: hit.video_id,
          title: hit.title,
          thumbnail_url: hit.thumbnail_url,
          channel_title: hit.channel_title,
          view_count_text: viewsNum > 0 ? `${viewsCompact} views` : null,
          published_time_text: publishedRel,
        };
        onFavoriteChange?.(hit.video_id, res.is_favorited, item);
        toast.success(
          res.is_favorited
            ? t('pages.channelDiscovery.outlierFavAdded', 'Vídeo favoritado no seu lançamento.')
            : t('pages.channelDiscovery.outlierFavRemoved', 'Removido dos favoritos.'),
        );
      } catch {
        toast.error(t('pages.channelDiscovery.outlierFavFailed', 'Não foi possível atualizar favorito.'));
      } finally {
        setFavLoading(false);
      }
    },
    [
      launchId,
      favLoading,
      hit,
      viewsCompact,
      publishedRel,
      viewsNum,
      onFavoriteChange,
    ],
  );

  const iconBtnClass =
    'flex h-9 flex-1 items-center justify-center rounded-lg border border-border/80 bg-zinc-900/80 text-muted-foreground transition-colors hover:bg-zinc-800 hover:text-foreground';

  return (
    <article className="flex flex-col overflow-hidden rounded-xl border border-border/60 bg-[#141414] shadow-sm">
      <a
        href={`${YOUTUBE_WATCH}${hit.video_id}`}
        target="_blank"
        rel="noopener noreferrer"
        className="relative block aspect-video w-full bg-zinc-900"
      >
        <img
          src={thumb}
          alt=""
          referrerPolicy="no-referrer"
          className="h-full w-full object-cover"
        />
        <div className="absolute bottom-2 left-2 flex max-w-[calc(100%-0.5rem)] flex-wrap items-center gap-1">
          {duration ? (
            <span className="rounded-md bg-black/75 px-1.5 py-0.5 text-[11px] font-medium text-white">
              {duration}
            </span>
          ) : null}
          {languageLabel ? (
            <span className="rounded-md bg-black/75 px-1.5 py-0.5 text-[11px] font-medium text-white">
              {languageLabel}
            </span>
          ) : null}
          {hit.video_format === 'short' ? (
            <span className="rounded-md bg-black/75 px-1.5 py-0.5 text-[11px] font-medium text-white">
              Short
            </span>
          ) : null}
          {revenue ? (
            <span className="inline-flex items-center gap-0.5 rounded-md bg-emerald-600 px-1.5 py-0.5 text-[11px] font-semibold text-white">
              <span className="text-[10px]">$</span>
              {revenue}
            </span>
          ) : null}
        </div>
      </a>

      <div className="flex flex-1 flex-col gap-2 p-3">
        <div className="flex items-start gap-2">
          <a
            href={`${YOUTUBE_WATCH}${hit.video_id}`}
            target="_blank"
            rel="noopener noreferrer"
            className="line-clamp-2 min-w-0 flex-1 text-sm font-semibold leading-snug text-foreground hover:text-brand"
          >
            {hit.title || hit.video_id}
          </a>
          <div className="relative shrink-0" ref={menuRef}>
            <button
              type="button"
              className="rounded-full p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
              aria-label={t('pages.channelDiscovery.outlierMoreOptions', 'Mais opções')}
              onClick={() => setMenuOpen((o) => !o)}
            >
              <MoreVertical className="size-4" />
            </button>
            {menuOpen ? (
              <div
                className="absolute right-0 top-full z-50 mt-1 min-w-[220px] rounded-xl border border-border bg-zinc-900 py-1 shadow-xl"
                role="menu"
              >
                <MenuLink
                  href={
                    hit.channel_id
                      ? `/dashboard/video-explorer?q=${encodeURIComponent(hit.channel_title || '')}`
                      : `/dashboard/video-explorer?q=${explorerSearchQ}`
                  }
                  icon={<Sparkles className="size-4" />}
                  label={t(
                    'pages.channelDiscovery.outlierMenuChannelOutliers',
                    'Outliers do canal',
                  )}
                  onClick={() => setMenuOpen(false)}
                />
                <MenuLink
                  href="/dashboard/niche-explorer"
                  icon={<Bot className="size-4" />}
                  label={t('pages.channelDiscovery.outlierMenuAnalyzeNiche', 'Analisar nicho')}
                  onClick={() => setMenuOpen(false)}
                />
                <button
                  type="button"
                  role="menuitem"
                  className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm text-foreground hover:bg-muted"
                  onClick={() => {
                    downloadThumbnail(thumb, hit.video_id);
                    setMenuOpen(false);
                    toast.success(t('pages.channelDiscovery.outlierThumbDownload', 'Download iniciado.'));
                  }}
                >
                  {t('pages.channelDiscovery.outlierMenuDownloadThumb', 'Baixar thumbnail')}
                  <Download className="size-4 shrink-0 text-muted-foreground" />
                </button>
                <button
                  type="button"
                  role="menuitem"
                  className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm text-foreground hover:bg-muted"
                  onClick={() => {
                    setMenuOpen(false);
                    window.dispatchEvent(new CustomEvent('tubequant:reload-outlier-feed'));
                    toast.info(
                      t('pages.channelDiscovery.outlierMenuRefresh', 'A recarregar lista…'),
                    );
                  }}
                >
                  {t('pages.channelDiscovery.outlierMenuUpdateChannel', 'Atualizar canal')}
                  <RefreshCw className="size-4 shrink-0 text-muted-foreground" />
                </button>
                <a
                  href={`${YOUTUBE_WATCH}${hit.video_id}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  role="menuitem"
                  className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm text-red-400 hover:bg-muted"
                  onClick={() => setMenuOpen(false)}
                >
                  {t('pages.channelDiscovery.outlierMenuReportVideo', 'Reportar vídeo indisponível')}
                  <AlertCircle className="size-4 shrink-0" />
                </a>
                {hit.channel_id ? (
                  <a
                    href={`${YOUTUBE_CHANNEL}${hit.channel_id}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    role="menuitem"
                    className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm text-red-400 hover:bg-muted"
                    onClick={() => setMenuOpen(false)}
                  >
                    {t(
                      'pages.channelDiscovery.outlierMenuReportChannel',
                      'Reportar canal indisponível',
                    )}
                    <AlertCircle className="size-4 shrink-0" />
                  </a>
                ) : null}
              </div>
            ) : null}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-x-1.5 text-xs text-muted-foreground">
          <span className="truncate font-medium text-foreground/90">{handle}</span>
          {hit.channel_sub_count != null && hit.channel_sub_count > 0 ? (
            <>
              <span>·</span>
              <span>
                {formatSubscribersCount(hit.channel_sub_count)}{' '}
                {t('pages.channelDiscovery.outlierSubsSuffix', 'inscritos')}
              </span>
            </>
          ) : null}
          {publishedRel ? (
            <>
              <span>·</span>
              <span>{publishedRel}</span>
            </>
          ) : null}
        </div>

        {multLabel ? (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span
              className={cn(
                'rounded px-1.5 py-0.5 text-[11px] font-bold tabular-nums',
                multiplierPillClass(mult!),
              )}
            >
              {multLabel}
            </span>
            <span className="text-foreground/90">
              {avgCompact != null
                ? t('pages.channelDiscovery.outlierViewsVsAvg', '{{views}} views vs {{avg}} avg')
                    .replace('{{views}}', viewsCompact)
                    .replace('{{avg}}', avgCompact)
                : t('pages.channelDiscovery.outlierViewsOnly', '{{views}} views').replace(
                    '{{views}}',
                    viewsCompact,
                  )}
            </span>
          </div>
        ) : null}

        <div className="mt-auto flex gap-1.5 pt-1">
          <button
            type="button"
            className={cn(
              iconBtnClass,
              isFavorited && 'border-amber-500/40 bg-amber-500/10 text-amber-400',
            )}
            title={
              isFavorited
                ? t('pages.videos.unfavorite', 'Remover dos favoritos')
                : t('pages.channelDiscovery.outlierBookmark', 'Favoritar')
            }
            onClick={handleFavorite}
            disabled={favLoading}
          >
            {favLoading ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Bookmark className={cn('size-4', isFavorited && 'fill-current')} />
            )}
          </button>
          <Link
            href={`/dashboard/video-explorer?q=${explorerSearchQ}${launchId ? `&launch_id=${launchId}` : ''}`}
            className={iconBtnClass}
            title={t('pages.channelDiscovery.outlierSearchSimilar', 'Pesquisar similares')}
          >
            <Search className="size-4" />
          </Link>
          <Link
            href={modelarHref}
            className={iconBtnClass}
            title={t('pages.videos.modelarEsteSucesso', 'Modelar este sucesso')}
          >
            <Lightbulb className="size-4" />
          </Link>
          <button
            type="button"
            className={cn(iconBtnClass, menuOpen && 'bg-zinc-800 text-foreground')}
            title={t('pages.channelDiscovery.outlierMoreOptions', 'Mais opções')}
            onClick={() => setMenuOpen((o) => !o)}
          >
            <MoreVertical className="size-4" />
          </button>
        </div>
      </div>
    </article>
  );
}

function MenuLink({
  href,
  icon,
  label,
  onClick,
}: {
  href: string;
  icon: React.ReactNode;
  label: string;
  onClick: () => void;
}) {
  return (
    <Link
      href={href}
      role="menuitem"
      className="flex w-full items-center justify-between gap-2 px-3 py-2 text-sm text-foreground hover:bg-muted"
      onClick={onClick}
    >
      {label}
      <span className="shrink-0 text-muted-foreground">{icon}</span>
    </Link>
  );
}
