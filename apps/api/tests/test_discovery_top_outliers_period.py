"""
Testes HTTP de integração: GET /api/discovery/top-outliers e filtro days_ago (published_at).

Sem scrape na rota — resposta imediata; dados com published_at já no índice.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache

_NOW = datetime.now(timezone.utc)


def _seed_period_fixtures(db_session) -> dict[str, str]:
    """Três vídeos com inscritos/views que passam filtros default da UI."""
    rows = [
        {
            "video_id": "period_recent01",
            "title": "Recent Video",
            "view_count": 500_000,
            "subscriber_count": 50_000,
            "outlier_score": 10.0,
            "published_at": _NOW - timedelta(days=20),
        },
        {
            "video_id": "period_old0001",
            "title": "Old Video",
            "view_count": 500_000,
            "subscriber_count": 50_000,
            "outlier_score": 10.0,
            "published_at": _NOW - timedelta(days=300),
        },
        {
            "video_id": "period_nopub01",
            "title": "No Published At",
            "view_count": 500_000,
            "subscriber_count": 50_000,
            "outlier_score": 10.0,
            "published_at": None,
        },
    ]
    for r in rows:
        db_session.add(
            YoutubeVideoDiscoveryCache(
                video_id=r["video_id"],
                title=r["title"],
                view_count=r["view_count"],
                subscriber_count=r["subscriber_count"],
                outlier_score=r["outlier_score"],
                published_at=r["published_at"],
                first_seen_at=_NOW,
                is_short=False,
                country="BR",
            )
        )
    db_session.commit()
    return {r["video_id"]: r["video_id"] for r in rows}


class TestTopOutliersPeriodFilterHttp:
    """Requisições reais ao endpoint (TestClient + SQLite)."""

    def test_requires_auth(self, client):
        res = client.get("/api/discovery/top-outliers")
        assert res.status_code == 401

    def test_all_time_returns_all_seeded(self, client, auth_headers, db_session):
        _seed_period_fixtures(db_session)
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"min_z_score": 0, "limit": 50},
        )
        assert res.status_code == 200
        data = res.json()
        ids = {it["video_id"] for it in data["items"]}
        assert "period_recent01" in ids
        assert "period_old0001" in ids
        assert "period_nopub01" in ids
        assert data["meta"]["days_ago"] is None
        assert data["meta"]["published_at_missing_in_index"] is None

    def test_days_ago_180_excludes_old_and_null_published(self, client, auth_headers, db_session):
        _seed_period_fixtures(db_session)
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"min_z_score": 0, "days_ago": 180, "limit": 50},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["meta"]["days_ago"] == 180
        assert data["meta"]["published_at_missing_in_index"] >= 1
        ids = {it["video_id"] for it in data["items"]}
        assert "period_recent01" in ids
        assert "period_old0001" not in ids  # 300d > 180d
        assert "period_nopub01" not in ids

    def test_days_ago_30_only_very_recent(self, client, auth_headers, db_session):
        _seed_period_fixtures(db_session)
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"min_z_score": 0, "days_ago": 30, "limit": 50},
        )
        assert res.status_code == 200
        data = res.json()
        ids = {it["video_id"] for it in data["items"]}
        assert ids == {"period_recent01"}

    def test_response_fast_without_scrape(self, client, auth_headers, db_session):
        """Garante que a rota não dispara backfill síncrono (sem mock de rede)."""
        import time

        _seed_period_fixtures(db_session)
        t0 = time.monotonic()
        res = client.get(
            "/api/discovery/top-outliers",
            headers=auth_headers,
            params={"min_z_score": 0, "days_ago": 365, "limit": 50},
        )
        elapsed = time.monotonic() - t0
        assert res.status_code == 200
        assert elapsed < 3.0, f"rota demorou {elapsed:.1f}s — backfill síncrono ainda presente?"

    @pytest.mark.parametrize("days,expected_ids", [
        (None, {"period_recent01", "period_old0001", "period_nopub01"}),
        (180, {"period_recent01"}),
        (400, {"period_recent01", "period_old0001"}),
    ])
    def test_period_matrix(self, client, auth_headers, db_session, days, expected_ids):
        _seed_period_fixtures(db_session)
        params = {"min_z_score": 0, "limit": 50}
        if days is not None:
            params["days_ago"] = days
        res = client.get("/api/discovery/top-outliers", headers=auth_headers, params=params)
        assert res.status_code == 200
        ids = {it["video_id"] for it in res.json()["items"]}
        assert expected_ids <= ids
