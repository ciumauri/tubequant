"""Orchestrator: run scraper only when interval elapsed, with lock and history."""
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories.scraper_runs_repository import ScraperRunsRepository
from app.repositories.scraper_settings_repository import ScraperSettingsRepository
from app.schemas.scraper_scheduler import ScraperExecutionResult
from app.services.lock_service import get_lock_service

LOCK_TTL_SECONDS = 3600
LOCK_KEY_PREFIX = "lock:scraper:"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ScraperSchedulerService:
    def __init__(self, db: Session):
        self.db = db
        self.settings_repo = ScraperSettingsRepository(db)
        self.runs_repo = ScraperRunsRepository(db)

    def run_scraper_if_needed(
        self,
        scraper_name: str,
        runner: Callable[[], int],
        interval_days: int | None = None,
    ) -> ScraperExecutionResult:
        """
        Run scraper only if last_run_at is None or now > last_run_at + run_interval_days.
        Uses lock to prevent concurrent runs. Records history.
        """
        interval = interval_days if interval_days is not None else settings.default_scraper_interval_days
        settings_row = self.settings_repo.create_default_if_missing(scraper_name, interval_days=interval)

        if not settings_row.is_enabled:
            return ScraperExecutionResult(
                scraper_name=scraper_name,
                executed=False,
                status="disabled",
                message="Scraper is disabled",
            )

        if settings_row.last_run_at is not None:
            last = settings_row.last_run_at
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            next_run = last + timedelta(days=settings_row.run_interval_days)
            if _now() < next_run:
                run = self.runs_repo.mark_skipped(
                    scraper_name,
                    reason=f"Interval not elapsed (next run after {next_run.isoformat()})",
                )
                return ScraperExecutionResult(
                    scraper_name=scraper_name,
                    executed=False,
                    status="skipped",
                    message="Interval not elapsed",
                    started_at=run.started_at,
                    finished_at=run.finished_at,
                )

        lock_key = f"{LOCK_KEY_PREFIX}{scraper_name}"
        lock = get_lock_service(self.db)
        if not lock.acquire(lock_key, LOCK_TTL_SECONDS):
            return ScraperExecutionResult(
                scraper_name=scraper_name,
                executed=False,
                status="already_running",
                message="Could not acquire lock (another run in progress)",
            )

        try:
            run = self.runs_repo.create_run(scraper_name)
            started_at = _now()
            try:
                items = runner()
                self.runs_repo.mark_success(run.id, items)
                self.settings_repo.update_last_run(scraper_name, started_at)
                finished_at = _now()
                return ScraperExecutionResult(
                    scraper_name=scraper_name,
                    executed=True,
                    status="success",
                    items_collected=items,
                    message="OK",
                    started_at=started_at,
                    finished_at=finished_at,
                )
            except Exception as e:
                err_msg = str(e)
                self.runs_repo.mark_failed(run.id, err_msg)
                return ScraperExecutionResult(
                    scraper_name=scraper_name,
                    executed=True,
                    status="failed",
                    message=err_msg,
                    started_at=started_at,
                    finished_at=_now(),
                )
        finally:
            lock.release(lock_key)

    def run_now(
        self,
        scraper_name: str,
        runner: Callable[[], int],
    ) -> ScraperExecutionResult:
        """Force run immediately (ignore interval). Used by Admin Run Now."""
        settings_row = self.settings_repo.create_default_if_missing(
            scraper_name,
            interval_days=settings.default_scraper_interval_days,
        )
        if not settings_row.is_enabled:
            return ScraperExecutionResult(
                scraper_name=scraper_name,
                executed=False,
                status="disabled",
                message="Scraper is disabled",
            )

        lock_key = f"{LOCK_KEY_PREFIX}{scraper_name}"
        lock = get_lock_service(self.db)
        if not lock.acquire(lock_key, LOCK_TTL_SECONDS):
            return ScraperExecutionResult(
                scraper_name=scraper_name,
                executed=False,
                status="already_running",
                message="Could not acquire lock",
            )

        try:
            run = self.runs_repo.create_run(scraper_name)
            started_at = _now()
            try:
                items = runner()
                self.runs_repo.mark_success(run.id, items)
                self.settings_repo.update_last_run(scraper_name, started_at)
                return ScraperExecutionResult(
                    scraper_name=scraper_name,
                    executed=True,
                    status="success",
                    items_collected=items,
                    message="OK",
                    started_at=started_at,
                    finished_at=_now(),
                )
            except Exception as e:
                self.runs_repo.mark_failed(run.id, str(e))
                return ScraperExecutionResult(
                    scraper_name=scraper_name,
                    executed=True,
                    status="failed",
                    message=str(e),
                    started_at=started_at,
                    finished_at=_now(),
                )
        finally:
            lock.release(lock_key)
