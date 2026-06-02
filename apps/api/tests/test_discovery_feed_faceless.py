"""Feed top-outliers: filtro faceless_only via coluna is_faceless."""

from datetime import datetime, timedelta, timezone

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.pro.application.use_cases.get_discovery_feed import GetDiscoveryFeedUseCase
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)
from app.utils.discovery_video_heuristics import classify_faceless_heuristic


def test_classify_faceless_heuristic_pt_channel():
    assert classify_faceless_heuristic("10 curiosidades", "Canal de Curiosidades") is True
    assert classify_faceless_heuristic("Meu dia", "Vlog da Maria") is False
    assert classify_faceless_heuristic("Random title", "BrandXYZ") is None


def test_list_discovery_feed_faceless_only_uses_column(db_session):
    now = datetime.now(timezone.utc)
    pub = now - timedelta(days=30)
    db_session.add_all(
        [
            YoutubeVideoDiscoveryCache(
                video_id="face01",
                channel_id="ch_face",
                title="Generic title",
                channel_title="BrandXYZ",
                view_count=100_000,
                subscriber_count=10_000,
                outlier_z_score=2.5,
                performance_vs_channel=1.5,
                video_format="long",
                is_short=False,
                duration_seconds=600,
                is_faceless=True,
                published_at=pub,
                first_seen_at=now,
                updated_at=now,
            ),
            YoutubeVideoDiscoveryCache(
                video_id="noface1",
                channel_id="ch_vlog",
                title="Daily vlog",
                channel_title="Jane Vlogs",
                view_count=100_000,
                subscriber_count=10_000,
                outlier_z_score=3.0,
                performance_vs_channel=2.0,
                video_format="long",
                is_short=False,
                duration_seconds=600,
                is_faceless=False,
                published_at=pub,
                first_seen_at=now,
                updated_at=now,
            ),
            YoutubeVideoDiscoveryCache(
                video_id="pending1",
                channel_id="ch_pend",
                title="Unknown",
                channel_title="Mystery Brand",
                view_count=80_000,
                subscriber_count=8_000,
                outlier_z_score=2.0,
                performance_vs_channel=1.2,
                video_format="long",
                is_short=False,
                duration_seconds=600,
                is_faceless=None,
                published_at=pub,
                first_seen_at=now,
                updated_at=now,
            ),
        ]
    )
    db_session.commit()

    repo = YoutubeVideoDiscoveryCacheRepository(db_session)
    rows, _ = repo.list_discovery_feed(
        min_z_score=1.0,
        published_within_days=180,
        shorts_only=False,
        duration_seconds_min=60,
        faceless_only=True,
        limit=50,
    )
    ids = {r.video_id for r in rows}
    assert ids == {"face01"}

    resp = GetDiscoveryFeedUseCase(db_session).execute(
        min_z_score=1.0,
        days_ago=180,
        shorts_only=False,
        duration_seconds_min=60,
        faceless_only=True,
        limit=50,
    )
    assert len(resp.items) == 1
    assert resp.items[0].video_id == "face01"
    assert resp.items[0].is_faceless is True
    assert resp.meta.faceless_unclassified_in_index == 1


def test_set_channel_faceless_propagates(db_session):
    now = datetime.now(timezone.utc)
    db_session.add_all(
        [
            YoutubeVideoDiscoveryCache(
                video_id="a1",
                channel_id="ch1",
                title="t1",
                first_seen_at=now,
                updated_at=now,
            ),
            YoutubeVideoDiscoveryCache(
                video_id="a2",
                channel_id="ch1",
                title="t2",
                first_seen_at=now,
                updated_at=now,
            ),
        ]
    )
    db_session.commit()
    repo = YoutubeVideoDiscoveryCacheRepository(db_session)
    n = repo.set_channel_faceless("ch1", True)
    db_session.commit()
    assert n == 2
    for vid in ("a1", "a2"):
        row = db_session.get(YoutubeVideoDiscoveryCache, vid)
        assert row is not None
        assert row.is_faceless is True
