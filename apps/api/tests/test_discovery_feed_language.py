"""Filtro de idioma no feed indexado."""

from datetime import datetime, timezone

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)


def test_list_discovery_feed_filters_by_content_language(db_session):
    now = datetime.now(timezone.utc)
    db_session.add_all(
        [
            YoutubeVideoDiscoveryCache(
                video_id="ptvid01",
                title="Como ganhar no YouTube",
                view_count=50_000,
                subscriber_count=10_000,
                outlier_z_score=2.0,
                performance_vs_channel=1.5,
                content_language="pt",
                first_seen_at=now,
                updated_at=now,
            ),
            YoutubeVideoDiscoveryCache(
                video_id="envid01",
                title="How to grow on YouTube",
                view_count=50_000,
                subscriber_count=10_000,
                outlier_z_score=2.0,
                performance_vs_channel=1.5,
                content_language="en",
                first_seen_at=now,
                updated_at=now,
            ),
        ]
    )
    db_session.commit()

    repo = YoutubeVideoDiscoveryCacheRepository(db_session)
    rows, _ = repo.list_discovery_feed(
        min_z_score=None,
        limit=50,
        content_languages=["pt"],
    )
    ids = {r.video_id for r in rows}
    assert ids == {"ptvid01"}
