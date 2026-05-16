"""Filtro de recência e parse de published_at no índice discovery."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from app.models.discovery_job_log import DiscoveryJobLog  # noqa: F401
from app.models.user import User, UserRole
from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
    _views_per_subscriber_score,
)
from app.utils.discovery_published_at import (
    parse_publish_date_from_watch_html,
    parse_relative_published_text,
    parse_video_published_at,
)


class TestParseVideoPublishedAt:
    def test_iso_from_data_api(self):
        dt = parse_video_published_at(published_time_text="2023-10-17T12:00:00Z")
        assert dt is not None
        assert dt.year == 2023
        assert dt.month == 10

    def test_relative_text_parsed(self):
        dt = parse_relative_published_text("há 9 dias")
        assert dt is not None
        assert (datetime.now(timezone.utc) - dt).days in range(8, 11)

    def test_publish_date_from_watch_html(self):
        html = '{"publishDate":"2024-03-15","title":"x"}'
        dt = parse_publish_date_from_watch_html(html)
        assert dt is not None
        assert dt.year == 2024
        assert dt.month == 3
        assert dt.day == 15


class TestViewsPerSubscriberScore:
    def test_recomputes_from_counts(self):
        assert _views_per_subscriber_score(2_200_000, 3_060_000) == pytest.approx(0.719, rel=0.01)

    def test_none_when_no_subs(self):
        assert _views_per_subscriber_score(100, None) is None


class TestListDiscoveryFeedPublishedFilter:
    def test_excludes_old_publish_date_within_six_months_window(self, db_session):
        now = datetime.now(timezone.utc)
        db_session.add(
            YoutubeVideoDiscoveryCache(
                video_id="oldvid01",
                title="Old",
                view_count=1_000_000,
                subscriber_count=100_000,
                outlier_score=10.0,
                published_at=now - timedelta(days=400),
                first_seen_at=now - timedelta(days=2),
                is_short=False,
            )
        )
        db_session.add(
            YoutubeVideoDiscoveryCache(
                video_id="newvid01",
                title="New",
                view_count=500_000,
                subscriber_count=50_000,
                outlier_score=10.0,
                published_at=now - timedelta(days=30),
                first_seen_at=now - timedelta(days=1),
                is_short=False,
            )
        )
        db_session.commit()

        rows, _ = YoutubeVideoDiscoveryCacheRepository(db_session).list_discovery_feed(
            min_z_score=None,
            published_within_days=180,
            limit=50,
        )
        ids = {r.video_id for r in rows}
        assert "newvid01" in ids
        assert "oldvid01" not in ids

    def test_recent_first_seen_does_not_bypass_old_publish(self, db_session):
        now = datetime.now(timezone.utc)
        db_session.add(
            YoutubeVideoDiscoveryCache(
                video_id="stalepub1",
                title="Stale",
                view_count=2_000_000,
                subscriber_count=3_000_000,
                outlier_score=16.0,
                published_at=now - timedelta(days=500),
                first_seen_at=now - timedelta(days=1),
                is_short=False,
            )
        )
        db_session.commit()

        rows, _ = YoutubeVideoDiscoveryCacheRepository(db_session).list_discovery_feed(
            min_z_score=None,
            published_within_days=180,
            limit=50,
        )
        assert all(r.video_id != "stalepub1" for r in rows)


class TestPlatformYoutubeApiKey:
    def test_does_not_use_paying_user_byok(self, db_session):
        from app.utils.discovery_youtube_api_key import get_platform_youtube_api_key_for_discovery

        user = User(email="paying@x.com", password_hash="x", role=UserRole.USER)
        db_session.add(user)
        db_session.commit()

        with patch("app.core.config.settings.youtube_api_key", ""):
            with patch(
                "app.utils.discovery_youtube_api_key.get_user_youtube_api_key",
                return_value="user-byok-key-1234567890",
            ) as mock_user_key:
                assert get_platform_youtube_api_key_for_discovery(db_session) is None
                mock_user_key.assert_not_called()
