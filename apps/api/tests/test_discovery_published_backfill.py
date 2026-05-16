"""Backfill de published_at via scraper (sem BYOK de utilizador)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.services.discovery_cache_published_backfill import backfill_missing_published_at


class TestBackfillMissingPublishedAt:
    @patch("app.services.discovery_cache_published_backfill.get_platform_youtube_api_key_for_discovery")
    @patch("app.services.discovery_cache_published_backfill.scrape_video_published_at_batch")
    def test_scraper_fills_published_at(self, mock_scrape, mock_platform_key, db_session):
        mock_platform_key.return_value = None
        now = datetime.now(timezone.utc)
        db_session.add(
            YoutubeVideoDiscoveryCache(
                video_id="vidback01",
                title="T",
                view_count=1000,
                subscriber_count=100,
                outlier_score=10.0,
                published_at=None,
                first_seen_at=now,
                is_short=False,
            )
        )
        db_session.commit()

        pub = now - timedelta(days=60)
        mock_scrape.return_value = {"vidback01": pub}

        n = backfill_missing_published_at(db_session, limit=10)
        assert n == 1

        row = db_session.get(YoutubeVideoDiscoveryCache, "vidback01")
        assert row is not None
        assert row.published_at is not None

    @patch("app.services.discovery_cache_published_backfill.fetch_video_and_channel_data")
    @patch("app.services.discovery_cache_published_backfill.get_platform_youtube_api_key_for_discovery")
    @patch("app.services.discovery_cache_published_backfill.scrape_video_published_at_batch")
    def test_period_filter_after_scrape(
        self, mock_scrape, mock_platform_key, mock_fetch, db_session
    ):
        mock_platform_key.return_value = None
        now = datetime.now(timezone.utc)
        for vid, days_ago in (("vidrecent1", 30), ("vidold0001", 400)):
            db_session.add(
                YoutubeVideoDiscoveryCache(
                    video_id=vid,
                    title=vid,
                    view_count=50_000,
                    subscriber_count=10_000,
                    outlier_score=5.0,
                    published_at=None,
                    first_seen_at=now,
                    is_short=False,
                )
            )
        db_session.commit()

        def _scrape_side_effect(ids, **kwargs):
            out = {}
            if "vidrecent1" in ids:
                out["vidrecent1"] = now - timedelta(days=30)
            if "vidold0001" in ids:
                out["vidold0001"] = now - timedelta(days=400)
            return out

        mock_scrape.side_effect = _scrape_side_effect
        backfill_missing_published_at(db_session, limit=10)

        from app.repositories.youtube_video_discovery_cache_repository import (
            YoutubeVideoDiscoveryCacheRepository,
        )

        rows, _ = YoutubeVideoDiscoveryCacheRepository(db_session).list_discovery_feed(
            min_z_score=None,
            published_within_days=180,
            limit=50,
        )
        ids = {r.video_id for r in rows}
        assert "vidrecent1" in ids
        assert "vidold0001" not in ids
        mock_fetch.assert_not_called()
