"""Admin endpoints for scraper scheduler: status, runs, interval, toggle, run-now."""
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_current_admin_user
from app.core.database import get_db
from app.models.user import User
from app.repositories.scraper_runs_repository import ScraperRunsRepository
from app.repositories.scraper_settings_repository import ScraperSettingsRepository
from app.schemas.scraper_scheduler import (
    ScraperExecutionResult,
    ScraperRunItem,
    ScraperStatusItem,
    ToggleBody,
    UpdateIntervalBody,
)
from app.services.scraper_scheduler_service import ScraperSchedulerService
from app.services.youtube_scraper import run_youtube_trending_scrape
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/admin/scrapers", tags=["admin-scrapers"])

YOUTUBE_TRENDING_SCRAPER_NAME = "youtube_trending_scraper"


@router.get("/status", response_model=list[ScraperStatusItem])
def get_scrapers_status(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Lista scrapers com interval_days, last_run_at, enabled, next_run_at, is_running."""
    settings_repo = ScraperSettingsRepository(db)
    runs_repo = ScraperRunsRepository(db)
    settings_repo.create_default_if_missing(YOUTUBE_TRENDING_SCRAPER_NAME)
    items = []
    for row in settings_repo.list_all():
        next_run = None
        if row.last_run_at:
            next_run = row.last_run_at + timedelta(days=row.run_interval_days)
            if next_run.tzinfo is None:
                next_run = next_run.replace(tzinfo=timezone.utc)
        items.append(
            ScraperStatusItem(
                name=row.scraper_name,
                interval_days=row.run_interval_days,
                last_run_at=row.last_run_at,
                enabled=row.is_enabled,
                next_run_at=next_run,
                is_running=runs_repo.has_running_run(row.scraper_name),
            )
        )
    return items


@router.get("/{scraper_name}/runs", response_model=list[ScraperRunItem])
def get_scraper_runs(
    scraper_name: str,
    limit: int = 20,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Histórico de execuções do scraper."""
    runs_repo = ScraperRunsRepository(db)
    runs = runs_repo.get_recent_runs(scraper_name, limit=limit)
    return [
        ScraperRunItem(
            id=r.id,
            scraper_name=r.scraper_name,
            status=r.status,
            started_at=r.started_at,
            finished_at=r.finished_at,
            duration_sec=r.duration_sec,
            items_collected=r.items_collected,
            error_message=r.error_message,
        )
        for r in runs
    ]


@router.patch("/{scraper_name}/interval")
def update_scraper_interval(
    scraper_name: str,
    body: UpdateIntervalBody,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Atualiza run_interval_days do scraper."""
    repo = ScraperSettingsRepository(db)
    row = repo.update_interval(scraper_name, body.run_interval_days)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scraper not found")
    return {"scraper_name": scraper_name, "run_interval_days": row.run_interval_days}


@router.patch("/{scraper_name}/toggle")
def toggle_scraper(
    scraper_name: str,
    body: ToggleBody,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Habilita ou desabilita o scraper."""
    repo = ScraperSettingsRepository(db)
    row = repo.toggle(scraper_name, body.enabled)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scraper not found")
    return {"scraper_name": scraper_name, "enabled": row.is_enabled}


@router.post("/{scraper_name}/run-now", response_model=ScraperExecutionResult)
def run_scraper_now(
    scraper_name: str,
    enable_outlier_ingest: bool = False,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Força execução imediata (ignora intervalo)."""
    # Por enquanto só permitir o scraper conhecido; futuramente registrar runners por nome
    if scraper_name != YOUTUBE_TRENDING_SCRAPER_NAME:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scraper not found")
    scheduler = ScraperSchedulerService(db)
    return scheduler.run_now(
        scraper_name,
        lambda: run_youtube_trending_scrape(
            db,
            user_id=str(current_user.id),
            auto_ingest_outliers=enable_outlier_ingest,
        ),
    )
