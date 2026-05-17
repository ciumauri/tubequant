"""Refresh discovery: reparo de inscritos em todos os vídeos do canal (não só lote de 200 views)."""

from datetime import datetime, timezone
from unittest.mock import patch

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.services.discovery_cache_refresh_service import DiscoveryCacheRefreshService


class TestSubscriberRepairAcrossIndex:
    @patch(
        "app.services.discovery_cache_refresh_service.DiscoveryCacheRefreshService._resolve_subscriber_counts"
    )
    def test_updates_all_videos_on_channel(self, mock_resolve, db_session):
        now = datetime.now(timezone.utc)
        cid = "UCrepair001"
        for vid, views in (("oldvid0001", 1_000_000), ("oldvid0002", 500_000)):
            db_session.add(
                YoutubeVideoDiscoveryCache(
                    video_id=vid,
                    channel_id=cid,
                    title=vid,
                    view_count=views,
                    subscriber_count=None,
                    outlier_score=None,
                    first_seen_at=now,
                    last_metrics_refresh_at=None,
                    is_short=False,
                )
            )
        db_session.commit()

        mock_resolve.return_value = {cid: 1_000_000}

        svc = DiscoveryCacheRefreshService(db_session)
        out = svc._refresh_subscribers_across_index("fake-api-key", [])

        assert out["channels_repaired"] == 1
        assert out["videos_updated"] == 2

        for vid in ("oldvid0001", "oldvid0002"):
            row = db_session.get(YoutubeVideoDiscoveryCache, vid)
            assert row.subscriber_count == 1_000_000
            assert row.outlier_score == row.view_count / 1_000_000
