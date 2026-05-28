"""Filtro content_type=video|short no feed top-outliers (índice global)."""

from datetime import datetime, timezone

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache

_NOW = datetime.now(timezone.utc)


def _seed_format_fixtures(db_session) -> None:
    db_session.add_all(
        [
            YoutubeVideoDiscoveryCache(
                video_id="long_ok",
                title="Tutorial completo de investimentos",
                channel_id="UCfmt01",
                view_count=100_000,
                subscriber_count=10_000,
                outlier_score=10.0,
                published_at=_NOW,
                first_seen_at=_NOW,
                is_short=False,
                video_format="long",
            ),
            YoutubeVideoDiscoveryCache(
                video_id="short_flagged",
                title="Dica rápida",
                channel_id="UCfmt02",
                view_count=500_000,
                subscriber_count=5_000,
                outlier_score=100.0,
                published_at=_NOW,
                first_seen_at=_NOW,
                is_short=True,
                video_format="short",
            ),
            YoutubeVideoDiscoveryCache(
                video_id="short_title_only",
                title="Hack viral #Shorts",
                channel_id="UCfmt03",
                view_count=200_000,
                subscriber_count=8_000,
                outlier_score=25.0,
                published_at=_NOW,
                first_seen_at=_NOW,
                is_short=False,
                video_format="short",
            ),
            YoutubeVideoDiscoveryCache(
                video_id="vertical_reel",
                title="Clip Instagram repost",
                channel_id="UCfmt04",
                view_count=80_000,
                subscriber_count=4_000,
                outlier_score=20.0,
                published_at=_NOW,
                first_seen_at=_NOW,
                is_short=False,
                video_format="short",
                duration_seconds=135,
            ),
        ]
    )
    db_session.commit()


class TestTopOutliersContentTypeFilter:
    def test_content_type_video_excludes_shorts(self, client, auth_headers, db_session):
        _seed_format_fixtures(db_session)
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"content_type": "video", "min_z_score": 0, "limit": 50},
        )
        assert res.status_code == 200
        ids = {it["video_id"] for it in res.json()["items"]}
        assert "long_ok" in ids
        assert "short_flagged" not in ids
        assert "short_title_only" not in ids
        assert "vertical_reel" not in ids

    def test_content_type_short_only_shorts(self, client, auth_headers, db_session):
        _seed_format_fixtures(db_session)
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"content_type": "short", "min_z_score": 0, "limit": 50},
        )
        assert res.status_code == 200
        ids = {it["video_id"] for it in res.json()["items"]}
        assert "long_ok" not in ids
        assert "short_flagged" in ids
        assert "short_title_only" in ids
        assert "vertical_reel" in ids

    def test_duration_minutes_from_excludes_short_clips(self, client, auth_headers, db_session):
        _seed_format_fixtures(db_session)
        db_session.add(
            YoutubeVideoDiscoveryCache(
                video_id="long_10min",
                title="Documentário",
                channel_id="UCfmt05",
                view_count=200_000,
                subscriber_count=20_000,
                outlier_score=10.0,
                published_at=_NOW,
                first_seen_at=_NOW,
                is_short=False,
                video_format="long",
                duration_seconds=600,
            )
        )
        db_session.commit()
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"duration_minutes_from": 1, "min_z_score": 0, "limit": 50},
        )
        assert res.status_code == 200
        ids = {it["video_id"] for it in res.json()["items"]}
        assert "long_10min" in ids
        assert "short_flagged" not in ids
