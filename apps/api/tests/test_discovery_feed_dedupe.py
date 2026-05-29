"""Filtros do feed de outliers no SQL (índice discovery)."""

from datetime import datetime, timezone

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.pro.application.use_cases.get_discovery_feed import (
    FEED_DEFAULT_MIN_Z_SCORE,
    GetDiscoveryFeedUseCase,
)
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)

_NOW = datetime.now(timezone.utc)


def test_sql_duration_filter_excludes_long_videos(db_session):
    db_session.add_all(
        [
            YoutubeVideoDiscoveryCache(
                video_id="short_clip",
                title="Clip curto",
                channel_id="UCdur",
                view_count=50_000,
                subscriber_count=10_000,
                outlier_score=5.0,
                outlier_z_score=2.0,
                loo_mean_views=20_000.0,
                performance_vs_channel=2.5,
                duration_seconds=180,
                published_at=_NOW,
                first_seen_at=_NOW,
                is_short=False,
                video_format="long",
            ),
            YoutubeVideoDiscoveryCache(
                video_id="live_long",
                title="Programa ao vivo",
                channel_id="UCdur",
                view_count=60_000,
                subscriber_count=10_000,
                outlier_score=6.0,
                outlier_z_score=2.5,
                loo_mean_views=20_000.0,
                performance_vs_channel=3.0,
                duration_seconds=7425,
                published_at=_NOW,
                first_seen_at=_NOW,
                is_short=False,
                video_format="long",
            ),
        ]
    )
    db_session.commit()

    repo = YoutubeVideoDiscoveryCacheRepository(db_session)
    rows, _ = repo.list_discovery_feed(
        min_z_score=None,
        duration_seconds_max=600,
        limit=50,
        offset=0,
    )
    ids = {r.video_id for r in rows}
    assert "short_clip" in ids
    assert "live_long" not in ids


def test_sql_performance_vs_channel_min(db_session):
    db_session.add_all(
        [
            YoutubeVideoDiscoveryCache(
                video_id="winner",
                title="Acima da média",
                channel_id="UCp",
                view_count=200_000,
                subscriber_count=10_000,
                outlier_score=20.0,
                outlier_z_score=2.0,
                loo_mean_views=80_000.0,
                performance_vs_channel=2.5,
                published_at=_NOW,
                first_seen_at=_NOW,
            ),
            YoutubeVideoDiscoveryCache(
                video_id="loser",
                title="Abaixo da média",
                channel_id="UCp",
                view_count=50_000,
                subscriber_count=10_000,
                outlier_score=5.0,
                outlier_z_score=-1.0,
                loo_mean_views=100_000.0,
                performance_vs_channel=0.5,
                published_at=_NOW,
                first_seen_at=_NOW,
            ),
        ]
    )
    db_session.commit()

    repo = YoutubeVideoDiscoveryCacheRepository(db_session)
    rows, _ = repo.list_discovery_feed(
        min_z_score=1.0,
        performance_vs_channel_min=1.0,
        limit=50,
        offset=0,
    )
    ids = {r.video_id for r in rows}
    assert "winner" in ids
    assert "loser" not in ids


def test_feed_default_min_z():
    assert FEED_DEFAULT_MIN_Z_SCORE >= 1.0
