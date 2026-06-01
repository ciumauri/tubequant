"""Filtro country no índice = país do canal, não região gl= da busca warm."""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.pro.application.use_cases.search_videos_live import SearchVideosLiveUseCase
from app.schemas.dashboard import ScrapedVideoItem

_NOW = datetime.now(timezone.utc)


def _seed_country_fixtures(db_session) -> None:
    """Canal IN (NDTV-style) não deve aparecer em filtro BR."""
    db_session.add_all(
        [
            YoutubeVideoDiscoveryCache(
                video_id="in_channel_vid",
                title="Notícias IA NDTV",
                channel_id="UCindia0001",
                view_count=1_400,
                subscriber_count=15_800_000,
                outlier_score=5.0,
                published_at=_NOW,
                first_seen_at=_NOW,
                country="IN",
                is_short=False,
            ),
            YoutubeVideoDiscoveryCache(
                video_id="br_channel_vid",
                title="Canal BR",
                channel_id="UCbrasil0001",
                view_count=50_000,
                subscriber_count=100_000,
                outlier_score=5.0,
                published_at=_NOW,
                first_seen_at=_NOW,
                country="BR",
                is_short=False,
            ),
            YoutubeVideoDiscoveryCache(
                video_id="legacy_wrong_br",
                title="Dublagem PT mas canal IN",
                channel_id="UCindia0002",
                view_count=10_000,
                subscriber_count=1_000_000,
                outlier_score=4.0,
                published_at=_NOW,
                first_seen_at=_NOW,
                country="BR",
                is_short=False,
            ),
        ]
    )
    db_session.commit()


class TestTopOutliersCountryFilterHttp:
    def test_country_br_excludes_indian_channels(self, client, auth_headers, db_session):
        _seed_country_fixtures(db_session)
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"country": "BR", "min_z_score": 0, "limit": 50},
        )
        assert res.status_code == 200
        ids = {it["video_id"] for it in res.json()["items"]}
        assert "br_channel_vid" in ids
        assert "in_channel_vid" not in ids

    def test_country_br_after_backfill_excludes_mislabeled_channel(
        self, client, auth_headers, db_session
    ):
        _seed_country_fixtures(db_session)
        from app.services.discovery_cache_refresh_service import DiscoveryCacheRefreshService

        svc = DiscoveryCacheRefreshService(db_session)
        with patch(
            "app.services.discovery_cache_refresh_service.fetch_channels_country_batch",
            return_value={"UCindia0002": "IN"},
        ):
            svc._refresh_channel_countries_across_index("fake-key", [])
        db_session.commit()
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"country": "BR", "min_z_score": 0, "limit": 50},
        )
        ids = {it["video_id"] for it in res.json()["items"]}
        assert "legacy_wrong_br" not in ids
        assert "br_channel_vid" in ids

    def test_country_in_only_indian_indexed(self, client, auth_headers, db_session):
        _seed_country_fixtures(db_session)
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"country": "IN", "min_z_score": 0, "limit": 50},
        )
        assert res.status_code == 200
        ids = {it["video_id"] for it in res.json()["items"]}
        assert "in_channel_vid" in ids
        assert "br_channel_vid" not in ids


class TestEnrichWithChannelCountry:
    def test_overwrites_search_region_with_channel_country(self, db_session):
        uc = SearchVideosLiveUseCase(db_session)
        items = [
            ScrapedVideoItem(
                video_id="v1",
                title="t",
                view_count_text=None,
                channel_title=None,
                thumbnail_url=None,
                channel_id="UCindia0001",
                country=None,
                scraped_at=None,
                source="warm",
            )
        ]
        with patch(
            "app.pro.application.use_cases.search_videos_live.fetch_channels_snippet_batch",
            return_value={"UCindia0001": {"country": "IN", "default_language": None}},
        ):
            out = uc._enrich_with_channel_metadata(items, data_api_key="fake-key")
        assert len(out) == 1
        assert out[0].country == "IN"


class TestRefreshChannelCountries:
    def test_backfill_updates_all_videos_for_channel(self, db_session):
        _seed_country_fixtures(db_session)
        from app.services.discovery_cache_refresh_service import DiscoveryCacheRefreshService

        svc = DiscoveryCacheRefreshService(db_session)
        with patch(
            "app.services.discovery_cache_refresh_service.fetch_channels_country_batch",
            return_value={"UCindia0002": "IN"},
        ):
            n = svc._refresh_channel_countries_across_index("fake-key", [])
        db_session.commit()
        row = (
            db_session.query(YoutubeVideoDiscoveryCache)
            .filter(YoutubeVideoDiscoveryCache.video_id == "legacy_wrong_br")
            .one()
        )
        assert row.country == "IN"
        assert n >= 1
