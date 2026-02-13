"""Testes do ScraperSchedulerService: intervalo, lock, histórico, run_if_needed."""
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import pytest

from app.models.scraper_runs import ScraperRun
from app.models.scraper_settings import ScraperSettings
from app.repositories.scraper_runs_repository import ScraperRunsRepository
from app.repositories.scraper_settings_repository import ScraperSettingsRepository
from app.services.scraper_scheduler_service import ScraperSchedulerService

SCRAPER_NAME = "test_scraper"


@pytest.fixture
def mock_lock():
    """Lock que sempre adquire e libera."""
    lock = Mock()
    lock.acquire = Mock(return_value=True)
    lock.release = Mock()
    return lock


@patch("app.services.scraper_scheduler_service.get_lock_service")
def test_executes_when_last_run_at_is_null(mock_get_lock, db_session, mock_lock):
    mock_get_lock.return_value = mock_lock
    service = ScraperSchedulerService(db_session)
    result = service.run_scraper_if_needed(SCRAPER_NAME, lambda: 42)
    assert result.executed is True
    assert result.status == "success"
    assert result.items_collected == 42
    settings_repo = ScraperSettingsRepository(db_session)
    row = settings_repo.get_by_name(SCRAPER_NAME)
    assert row.last_run_at is not None
    runs_repo = ScraperRunsRepository(db_session)
    runs = runs_repo.get_recent_runs(SCRAPER_NAME, limit=5)
    assert len(runs) >= 1
    assert runs[0].status == "success"
    assert runs[0].items_collected == 42


@patch("app.services.scraper_scheduler_service.get_lock_service")
def test_does_not_execute_when_within_interval(mock_get_lock, db_session, mock_lock):
    mock_get_lock.return_value = mock_lock
    settings_repo = ScraperSettingsRepository(db_session)
    settings_repo.create_default_if_missing(SCRAPER_NAME, interval_days=7)
    row = settings_repo.get_by_name(SCRAPER_NAME)
    row.last_run_at = datetime.now(timezone.utc) - timedelta(days=2)
    db_session.commit()
    db_session.refresh(row)

    service = ScraperSchedulerService(db_session)
    result = service.run_scraper_if_needed(SCRAPER_NAME, lambda: 99)
    assert result.executed is False
    assert result.status == "skipped"
    runs_repo = ScraperRunsRepository(db_session)
    runs = runs_repo.get_recent_runs(SCRAPER_NAME, limit=5)
    assert any(r.status == "skipped" for r in runs)


@patch("app.services.scraper_scheduler_service.get_lock_service")
def test_executes_when_interval_elapsed(mock_get_lock, db_session, mock_lock):
    mock_get_lock.return_value = mock_lock
    settings_repo = ScraperSettingsRepository(db_session)
    settings_repo.create_default_if_missing(SCRAPER_NAME, interval_days=1)
    row = settings_repo.get_by_name(SCRAPER_NAME)
    row.last_run_at = datetime.now(timezone.utc) - timedelta(days=2)
    db_session.commit()
    db_session.refresh(row)

    service = ScraperSchedulerService(db_session)
    result = service.run_scraper_if_needed(SCRAPER_NAME, lambda: 10)
    assert result.executed is True
    assert result.status == "success"
    assert result.items_collected == 10


@patch("app.services.scraper_scheduler_service.get_lock_service")
def test_does_not_execute_when_lock_not_acquired(mock_get_lock, db_session):
    lock = Mock()
    lock.acquire = Mock(return_value=False)
    mock_get_lock.return_value = lock

    service = ScraperSchedulerService(db_session)
    result = service.run_scraper_if_needed(SCRAPER_NAME, lambda: 1)
    assert result.executed is False
    assert result.status == "already_running"


@patch("app.services.scraper_scheduler_service.get_lock_service")
def test_marks_failed_when_runner_raises(mock_get_lock, db_session, mock_lock):
    mock_get_lock.return_value = mock_lock
    service = ScraperSchedulerService(db_session)

    def failing_runner():
        raise ValueError("scraper error")

    result = service.run_scraper_if_needed(SCRAPER_NAME, failing_runner)
    assert result.executed is True
    assert result.status == "failed"
    assert "scraper error" in result.message
    runs_repo = ScraperRunsRepository(db_session)
    runs = runs_repo.get_recent_runs(SCRAPER_NAME, limit=5)
    assert runs[0].status == "failed"
    assert runs[0].error_message is not None


@patch("app.services.scraper_scheduler_service.get_lock_service")
def test_updates_last_run_at_on_success(mock_get_lock, db_session, mock_lock):
    mock_get_lock.return_value = mock_lock
    service = ScraperSchedulerService(db_session)
    before = datetime.now(timezone.utc)
    service.run_scraper_if_needed(SCRAPER_NAME, lambda: 0)
    after = datetime.now(timezone.utc)
    settings_repo = ScraperSettingsRepository(db_session)
    row = settings_repo.get_by_name(SCRAPER_NAME)
    assert row.last_run_at is not None
    last = row.last_run_at.replace(tzinfo=timezone.utc) if row.last_run_at.tzinfo is None else row.last_run_at
    assert before <= last <= after + timedelta(seconds=2)


@patch("app.services.scraper_scheduler_service.get_lock_service")
def test_creates_run_history_correctly(mock_get_lock, db_session, mock_lock):
    mock_get_lock.return_value = mock_lock
    service = ScraperSchedulerService(db_session)
    service.run_scraper_if_needed(SCRAPER_NAME, lambda: 7)
    runs_repo = ScraperRunsRepository(db_session)
    runs = runs_repo.get_recent_runs(SCRAPER_NAME, limit=5)
    assert len(runs) >= 1
    r = runs[0]
    assert r.scraper_name == SCRAPER_NAME
    assert r.status == "success"
    assert r.items_collected == 7
    assert r.started_at is not None
    assert r.finished_at is not None


@patch("app.services.scraper_scheduler_service.get_lock_service")
def test_disabled_returns_status_disabled(mock_get_lock, db_session, mock_lock):
    mock_get_lock.return_value = mock_lock
    settings_repo = ScraperSettingsRepository(db_session)
    settings_repo.create_default_if_missing(SCRAPER_NAME)
    settings_repo.toggle(SCRAPER_NAME, False)

    service = ScraperSchedulerService(db_session)
    result = service.run_scraper_if_needed(SCRAPER_NAME, lambda: 1)
    assert result.executed is False
    assert result.status == "disabled"
