"""Feed de outliers a partir do índice global persistido (sem filtro por usuário)."""

from sqlalchemy.orm import Session

from app.models.youtube_channel_discovery_baseline import YoutubeChannelDiscoveryBaseline
from app.repositories.youtube_video_discovery_cache_repository import YoutubeVideoDiscoveryCacheRepository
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
        exclude_music: bool = False,
    ) -> DiscoveryFeedResponse:
        repo = YoutubeVideoDiscoveryCacheRepository(self._db)
        z_min = float(min_z_score) if min_z_score > 0 else None
        rows, has_more = repo.list_discovery_feed(
            min_z_score=z_min,
            first_seen_within_days=days_ago,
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
            exclude_music=exclude_music,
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
            mult = float(r.outlier_score) if r.outlier_score is not None else None
            vc = int(r.view_count) if r.view_count is not None else None
            cb_model = None
            if r.channel_id and r.channel_id in baseline_map:
                bb = baseline_map[r.channel_id]
                cb_model = DiscoveryFeedChannelBaseline(
                    mean_view_count=float(bb.mean_view_count),
                    std_view_count=float(bb.std_view_count) if bb.std_view_count is not None else None,
                    sample_n=int(bb.sample_n),
                )
            items.append(
                DiscoveryFeedItem(
                    video_id=r.video_id,
                    title=r.title,
                    thumbnail=r.thumbnail_url,
                    channel_id=r.channel_id,
                    channel=r.channel_title,
                    stats=DiscoveryFeedVideoStats(
                        views=vc,
                        z_score=round(z, 2) if z is not None else None,
                        performance_multiplier=round(mult, 1) if mult is not None else None,
                        is_explosive=bool(z is not None and z > 3.5),
                    ),
                    channel_baseline=cb_model,
                )
            )
        return DiscoveryFeedResponse(
            items=items,
            meta=DiscoveryFeedMeta(
                min_z_score=float(min_z_score),
                days_ago=float(days_ago) if days_ago is not None else None,
                count=len(items),
                offset=int(offset),
                limit=int(limit),
                has_more=has_more,
            ),
        )
