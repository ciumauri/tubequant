"""Repository for scraper_runs table."""
from datetime import datetime, timezone

from sqlalchemy import select, desc
from sqlalchemy.orm import Session

from app.models.scraper_runs import ScraperRun


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ScraperRunsRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_run(self, scraper_name: str) -> ScraperRun:
        run = ScraperRun(scraper_name=scraper_name, status="running")
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def mark_success(self, run_id: int, items_collected: int) -> ScraperRun | None:
        run = self.db.get(ScraperRun, run_id)
        if not run:
            return None
        run.status = "success"
        run.finished_at = _now()
        if run.started_at:
            start = run.started_at.replace(tzinfo=timezone.utc) if run.started_at.tzinfo is None else run.started_at
            delta = (run.finished_at - start).total_seconds()
            run.duration_sec = int(delta)
        run.items_collected = items_collected
        run.error_message = None
        self.db.commit()
        self.db.refresh(run)
        return run

    def mark_failed(self, run_id: int, error_message: str) -> ScraperRun | None:
        run = self.db.get(ScraperRun, run_id)
        if not run:
            return None
        run.status = "failed"
        run.finished_at = _now()
        if run.started_at:
            start = run.started_at.replace(tzinfo=timezone.utc) if run.started_at.tzinfo is None else run.started_at
            delta = (run.finished_at - start).total_seconds()
            run.duration_sec = int(delta)
        run.error_message = (error_message or "")[:4096]
        self.db.commit()
        self.db.refresh(run)
        return run

    def mark_skipped(self, scraper_name: str, reason: str) -> ScraperRun:
        run = ScraperRun(
            scraper_name=scraper_name,
            status="skipped",
            finished_at=_now(),
            error_message=reason[:4096] if reason else None,
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def get_recent_runs(self, scraper_name: str, limit: int = 20) -> list[ScraperRun]:
        stmt = (
            select(ScraperRun)
            .where(ScraperRun.scraper_name == scraper_name)
            .order_by(desc(ScraperRun.started_at))
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def has_running_run(self, scraper_name: str) -> bool:
        """True se a run mais recente do scraper está com status 'running'."""
        runs = self.get_recent_runs(scraper_name, limit=1)
        return bool(runs and runs[0].status == "running")
