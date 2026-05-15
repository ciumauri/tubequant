"""Rotas admin de monitorização discovery (índice, logs Celery, enfileirar jobs)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from app.models.discovery_job_log import DiscoveryJobLog


class TestAdminDiscoveryJobLogs:
    def test_requires_auth(self, client):
        res = client.get("/api/admin/discovery/job-logs")
        assert res.status_code == 401

    def test_forbidden_for_non_admin(self, client, auth_headers):
        res = client.get("/api/admin/discovery/job-logs", headers=auth_headers)
        assert res.status_code == 403

    def test_returns_chronological_order(self, client, auth_headers_admin, db_session):
        now = datetime.now(timezone.utc)
        db_session.add(
            DiscoveryJobLog(
                id=1,
                job_name="warm_discovery_cache_regions",
                level="INFO",
                message="primeiro",
                payload=None,
                created_at=now - timedelta(seconds=30),
            )
        )
        db_session.add(
            DiscoveryJobLog(
                id=2,
                job_name="warm_discovery_cache_regions",
                level="INFO",
                message="segundo",
                payload=None,
                created_at=now,
            )
        )
        db_session.commit()

        res = client.get("/api/admin/discovery/job-logs?limit=10", headers=auth_headers_admin)
        assert res.status_code == 200
        data = res.json()["items"]
        assert len(data) == 2
        assert data[0]["message"] == "primeiro"
        assert data[1]["message"] == "segundo"


class TestAdminDiscoveryIndexCountryCounts:
    @patch("app.api.admin.YoutubeVideoDiscoveryCacheRepository")
    def test_admin_returns_totals(self, mock_repo_class, client, auth_headers_admin):
        mock_repo = MagicMock()
        mock_repo.count_index_by_country.return_value = (1200, {"US": 450, "BR": 750})
        mock_repo_class.return_value = mock_repo

        res = client.get("/api/admin/discovery/index-country-counts", headers=auth_headers_admin)
        assert res.status_code == 200
        body = res.json()
        assert body["total_indexed"] == 1200
        assert body["by_country"]["US"] == 450
        assert body["by_country"]["BR"] == 750


class TestAdminDiscoveryQueueJob:
    @patch(
        "app.discovery.worker.discovery_tasks.warm_discovery_cache_regions_task.delay",
        return_value=MagicMock(id="celery-task-1"),
    )
    def test_queue_warm_ok(self, _mock_delay, client, auth_headers_admin):
        res = client.post(
            "/api/admin/discovery/jobs/warm_discovery_cache_regions",
            headers={**auth_headers_admin, "Content-Type": "application/json"},
            json={},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["ok"] is True
        assert body["queued"] is True
        assert body["task_id"] == "celery-task-1"

    def test_queue_returns_503_when_delay_fails(self, client, auth_headers_admin):
        with patch(
            "app.discovery.worker.discovery_tasks.seed_discovery_popular_queries_task.delay",
            side_effect=RuntimeError("broker down"),
        ):
            res = client.post(
                "/api/admin/discovery/jobs/seed_discovery_popular_queries",
                headers={**auth_headers_admin, "Content-Type": "application/json"},
                json={},
            )
        assert res.status_code == 503
