"""Exclusão admin de vídeos do índice discovery."""

from datetime import datetime, timezone

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.models.youtube_video_discovery_excluded import YoutubeVideoDiscoveryExcluded

_NOW = datetime.now(timezone.utc)


def _seed(db_session, video_id: str = "adm_excl_01", country: str = "BR") -> None:
    db_session.add(
        YoutubeVideoDiscoveryCache(
            video_id=video_id,
            title="Vídeo errado",
            view_count=50_000,
            subscriber_count=10_000,
            outlier_score=5.0,
            published_at=_NOW,
            first_seen_at=_NOW,
            country=country,
            is_short=False,
        )
    )
    db_session.commit()


class TestAdminDiscoveryExcludeVideo:
    def test_requires_admin(self, client, auth_headers, db_session):
        _seed(db_session)
        res = client.delete("/api/admin/discovery/index-videos/adm_excl_01", headers=auth_headers)
        assert res.status_code == 403

    def test_admin_deletes_from_index(self, client, auth_headers_admin, db_session):
        _seed(db_session)
        res = client.delete("/api/admin/discovery/index-videos/adm_excl_01", headers=auth_headers_admin)
        assert res.status_code == 200
        assert res.json()["ok"] is True
        assert db_session.get(YoutubeVideoDiscoveryCache, "adm_excl_01") is None
        assert db_session.get(YoutubeVideoDiscoveryExcluded, "adm_excl_01") is not None

    def test_admin_list_after_exclude(self, client, auth_headers_admin, db_session):
        _seed(db_session, "adm_excl_02")
        client.delete("/api/admin/discovery/index-videos/adm_excl_02", headers=auth_headers_admin)
        res = client.get(
            "/api/admin/discovery/index-videos",
            headers=auth_headers_admin,
            params={"min_z_score": 0, "limit": 50},
        )
        assert res.status_code == 200
        ids = {it["video_id"] for it in res.json()["items"]}
        assert "adm_excl_02" not in ids
