"""Use case: feed de outliers a partir do índice persistido (instantâneo)."""

from sqlalchemy.orm import Session

from app.repositories.youtube_video_discovery_cache_repository import YoutubeVideoDiscoveryCacheRepository
from app.schemas.discovery_feed import (
    DiscoveryFeedItem,
    DiscoveryFeedMeta,
    DiscoveryFeedResponse,
    DiscoveryFeedVideoStats,
)


class GetDiscoveryFeedUseCase:
    def __init__(self, db: Session):
        self._db = db

    def execute(
        self,
        *,
        min_z_score: float = 2.0,
        days_ago: float | None = None,
        limit: int = 50,
    ) -> DiscoveryFeedResponse:
        repo = YoutubeVideoDiscoveryCacheRepository(self._db)
        z_min = float(min_z_score) if min_z_score > 0 else None
        rows = repo.list_discovery_feed(
            min_z_score=z_min,
            first_seen_within_days=days_ago,
            limit=limit,
        )
        items: list[DiscoveryFeedItem] = []
        for r in rows:
            z = float(r.outlier_z_score) if r.outlier_z_score is not None else None
            mult = float(r.outlier_score) if r.outlier_score is not None else None
            vc = int(r.view_count) if r.view_count is not None else None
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
                )
            )
        return DiscoveryFeedResponse(
            items=items,
            meta=DiscoveryFeedMeta(
                min_z_score=float(min_z_score),
                days_ago=float(days_ago) if days_ago is not None else None,
                count=len(items),
            ),
        )
