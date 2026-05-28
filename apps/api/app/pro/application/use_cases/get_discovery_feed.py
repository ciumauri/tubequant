"""Feed de outliers a partir do índice global persistido (sem filtro por usuário)."""

from sqlalchemy.orm import Session

from app.models.youtube_channel_discovery_baseline import YoutubeChannelDiscoveryBaseline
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
class GetDiscoveryFeedUseCase:
    """Lê ``youtube_video_discovery_cache`` + baselines de canal — dados compartilhados na plataforma."""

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
    ) -> DiscoveryFeedResponse:
        repo = YoutubeVideoDiscoveryCacheRepository(self._db)
        z_min = float(min_z_score) if min_z_score > 0 else None

        period_days = float(days_ago) if days_ago is not None and float(days_ago) > 0 else None
        missing_pub = (
            repo.count_missing_published_at() if period_days is not None else None
        )

        rows, has_more = repo.list_discovery_feed(
            min_z_score=z_min,
            published_within_days=period_days,
            first_seen_within_days=discovered_within_days,
            limit=limit,
            offset=offset,
            title_contains=q,
            subscribers_min=subscribers_min,
            subscribers_max=subscribers_max,
            views_min=views_min,
            views_max=views_max,
            multiplier_min=multiplier_min,
            multiplier_max=multiplier_max,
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
        )

        cids = list({r.channel_id for r in rows if r.channel_id})
        baseline_map: dict[str, YoutubeChannelDiscoveryBaseline] = {}
        if cids:
            for b in (
                self._db.query(YoutubeChannelDiscoveryBaseline)
                .filter(YoutubeChannelDiscoveryBaseline.channel_id.in_(cids))
                .all()
            ):
                baseline_map[b.channel_id] = b

        items: list[DiscoveryFeedItem] = []
        for r in rows:
            z = float(r.outlier_z_score) if r.outlier_z_score is not None else None
            vc = int(r.view_count) if r.view_count is not None else None
            subs = int(r.subscriber_count) if r.subscriber_count is not None else None
            mult = None
            if vc is not None and subs is not None and subs > 0:
                mult = round(float(vc) / float(subs), 1)
            elif r.outlier_score is not None:
                mult = round(float(r.outlier_score), 1)
            cb_model = None
            if r.channel_id and r.channel_id in baseline_map:
                bb = baseline_map[r.channel_id]
                cb_model = DiscoveryFeedChannelBaseline(
                    mean_view_count=float(bb.mean_view_count),
                    std_view_count=float(bb.std_view_count) if bb.std_view_count is not None else None,
                    sample_n=int(bb.sample_n),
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
