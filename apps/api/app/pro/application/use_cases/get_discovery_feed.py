"""Feed de outliers a partir do índice global persistido (sem filtro por usuário)."""

from sqlalchemy.orm import Session

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)
from app.schemas.discovery_feed import (
    DiscoveryFeedChannelBaseline,
    DiscoveryFeedItem,
    DiscoveryFeedMeta,
    DiscoveryFeedResponse,
    DiscoveryFeedVideoStats,
)

FEED_DEFAULT_MIN_Z_SCORE = 1.0
FEED_DEFAULT_MIN_PERFORMANCE_VS_CHANNEL = 1.0
MAX_VIDEOS_PER_CHANNEL_IN_FEED = 3
_FEED_FETCH_OVERSCAN = 4


def _dedupe_feed_rows_by_channel(
    rows: list[YoutubeVideoDiscoveryCache],
    *,
    limit: int,
    max_per_channel: int = MAX_VIDEOS_PER_CHANNEL_IN_FEED,
) -> tuple[list[YoutubeVideoDiscoveryCache], bool]:
    picked: list[YoutubeVideoDiscoveryCache] = []
    counts: dict[str, int] = {}
    skipped_after_full = False
    for row in rows:
        key = (row.channel_id or "").strip() or row.video_id
        if counts.get(key, 0) >= max_per_channel:
            skipped_after_full = True
            continue
        counts[key] = counts.get(key, 0) + 1
        picked.append(row)
        if len(picked) >= limit:
            break
    has_more = skipped_after_full or len(rows) > len(picked)
    return picked, has_more


class GetDiscoveryFeedUseCase:
    """Lê ``youtube_video_discovery_cache`` — filtros aplicados no SQL."""

    def __init__(self, db: Session):
        self._db = db

    def execute(
        self,
        *,
        min_z_score: float = 0.0,
        days_ago: float | None = None,
        discovered_within_days: float | None = None,
        limit: int = 50,
        offset: int = 0,
        q: str | None = None,
        subscribers_min: int | None = None,
        subscribers_max: int | None = None,
        views_min: int | None = None,
        views_max: int | None = None,
        multiplier_min: float | None = None,
        multiplier_max: float | None = None,
        performance_vs_channel_min: float | None = None,
        performance_vs_channel_max: float | None = None,
        country: str | None = None,
        shorts_only: bool | None = None,
        duration_seconds_min: int | None = None,
        duration_seconds_max: int | None = None,
        exclude_music: bool = False,
        sort_by: str = "z_score",
        monetization_only: bool = False,
        faceless_only: bool = False,
        revenue_from: float | None = None,
        revenue_to: float | None = None,
        rpm_from: float | None = None,
        rpm_to: float | None = None,
        authenticity: str | None = None,
        exclude_title_keywords: list[str] | None = None,
        include_title_keywords: list[str] | None = None,
        content_languages: list[str] | None = None,
    ) -> DiscoveryFeedResponse:
        repo = YoutubeVideoDiscoveryCacheRepository(self._db)
        z_min = float(min_z_score) if min_z_score > 0 else None

        period_days = float(days_ago) if days_ago is not None and float(days_ago) > 0 else None
        missing_pub = (
            repo.count_missing_published_at() if period_days is not None else None
        )

        fetch_cap = min(max(limit * _FEED_FETCH_OVERSCAN, limit + 1), 100)
        rows, repo_has_more = repo.list_discovery_feed(
            min_z_score=z_min,
            published_within_days=period_days,
            first_seen_within_days=discovered_within_days,
            limit=fetch_cap,
            offset=offset,
            title_contains=q,
            subscribers_min=subscribers_min,
            subscribers_max=subscribers_max,
            views_min=views_min,
            views_max=views_max,
            multiplier_min=multiplier_min,
            multiplier_max=multiplier_max,
            performance_vs_channel_min=performance_vs_channel_min,
            performance_vs_channel_max=performance_vs_channel_max,
            country=country,
            shorts_only=shorts_only,
            duration_seconds_min=duration_seconds_min,
            duration_seconds_max=duration_seconds_max,
            exclude_music=exclude_music,
            sort_by=sort_by,
            monetization_only=monetization_only,
            faceless_only=faceless_only,
            revenue_from=revenue_from,
            revenue_to=revenue_to,
            rpm_from=rpm_from,
            rpm_to=rpm_to,
            authenticity=authenticity,
            exclude_title_keywords=exclude_title_keywords,
            include_title_keywords=include_title_keywords,
            content_languages=content_languages,
        )

        rows, dedupe_has_more = _dedupe_feed_rows_by_channel(rows, limit=limit)
        has_more = repo_has_more or dedupe_has_more

        items: list[DiscoveryFeedItem] = []
        for r in rows:
            z = float(r.outlier_z_score) if r.outlier_z_score is not None else None
            vc = int(r.view_count) if r.view_count is not None else None
            subs = int(r.subscriber_count) if r.subscriber_count is not None else None
            mult = None
            if r.performance_vs_channel is not None:
                mult = round(float(r.performance_vs_channel), 1)
            elif vc is not None and subs is not None and subs > 0:
                mult = round(float(vc) / float(subs), 1)
            elif r.outlier_score is not None:
                mult = round(float(r.outlier_score), 1)

            mean_loo = float(r.loo_mean_views) if r.loo_mean_views is not None else None
            cb_model = None
            if mean_loo is not None and mean_loo > 0:
                cb_model = DiscoveryFeedChannelBaseline(
                    mean_view_count=mean_loo,
                    std_view_count=None,
                    sample_n=None,
                )

            vf = (getattr(r, "video_format", None) or "").strip().lower()
            if vf not in ("short", "long"):
                vf = "short" if bool(r.is_short) else "long"
            items.append(
                DiscoveryFeedItem(
                    video_id=r.video_id,
                    title=r.title,
                    thumbnail=r.thumbnail_url,
                    channel_id=r.channel_id,
                    channel=r.channel_title,
                    video_format=vf,
                    duration_seconds=int(r.duration_seconds)
                    if getattr(r, "duration_seconds", None) is not None
                    and int(r.duration_seconds) > 0
                    else None,
                    published_at=r.published_at,
                    channel_subscriber_count=subs,
                    stats=DiscoveryFeedVideoStats(
                        views=vc,
                        z_score=round(z, 2) if z is not None else None,
                        performance_multiplier=mult,
                        is_explosive=bool(z is not None and z > 3.5),
                    ),
                    channel_baseline=cb_model,
                    country=(r.country or "").strip().upper() or None,
                    content_language=(getattr(r, "content_language", None) or "").strip()
                    or None,
                )
            )
        return DiscoveryFeedResponse(
            items=items,
            meta=DiscoveryFeedMeta(
                min_z_score=float(min_z_score),
                days_ago=period_days,
                count=len(items),
                offset=int(offset),
                limit=int(limit),
                has_more=has_more,
                published_at_missing_in_index=missing_pub,
            ),
        )
