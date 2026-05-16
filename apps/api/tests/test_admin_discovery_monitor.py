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
        "app.discovery.worker.discovery_tasks.backfill_discovery_published_at_task.delay",
        return_value=MagicMock(id="celery-task-backfill"),
    )
    def test_queue_backfill_published_ok(self, _mock_delay, client, auth_headers_admin):
        res = client.post(
            "/api/admin/discovery/jobs/backfill_discovery_published_at",
            headers={**auth_headers_admin, "Content-Type": "application/json"},
            json={},
        )
        assert res.status_code == 200
        assert res.json()["task_id"] == "celery-task-backfill"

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

class TestAdminDiscoveryTaskStatus:
    def test_requires_auth(self, client):
        res = client.get("/api/admin/discovery/tasks/x/status")
        assert res.status_code == 401

    def test_forbidden_for_non_admin(self, client, auth_headers):
        res = client.get("/api/admin/discovery/tasks/x/status", headers=auth_headers)
        assert res.status_code == 403

    @patch("app.discovery.worker.discovery_tasks.celery_app.AsyncResult")
    def test_returns_pending(self, mock_async_result, client, auth_headers_admin):
        inst = MagicMock()
        inst.state = "PENDING"
        inst.ready.return_value = False
        inst.failed.return_value = False
        mock_async_result.return_value = inst

        res = client.get("/api/admin/discovery/tasks/abc-task/status", headers=auth_headers_admin)
        assert res.status_code == 200
        body = res.json()
        assert body["task_id"] == "abc-task"
        assert body["state"] == "PENDING"
        assert body["ready"] is False
        assert body["error_message"] is None

    @patch("app.discovery.worker.discovery_tasks.celery_app.AsyncResult")
    def test_failure_includes_message(self, mock_async_result, client, auth_headers_admin):
        inst = MagicMock()
        inst.state = "FAILURE"
        inst.ready.return_value = True
        inst.failed.return_value = True
        inst.result = ValueError("boom")
        mock_async_result.return_value = inst

        res = client.get("/api/admin/discovery/tasks/t2/status", headers=auth_headers_admin)
        assert res.status_code == 200
        body = res.json()
        assert body["state"] == "FAILURE"
        assert body["ready"] is True
        assert "boom" in (body.get("error_message") or "")
