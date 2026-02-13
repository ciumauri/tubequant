"""Pydantic schemas for scraper scheduler API and execution result."""
from datetime import datetime

from pydantic import BaseModel


class ScraperExecutionResult(BaseModel):
    scraper_name: str
    executed: bool
    status: str  # disabled | skipped | already_running | success | failed
    items_collected: int = 0
    message: str = ""
    started_at: datetime | None = None
    finished_at: datetime | None = None


class ScraperStatusItem(BaseModel):
    name: str
    interval_days: int
    last_run_at: datetime | None
    enabled: bool
    next_run_at: datetime | None
    is_running: bool = False


class ScraperRunItem(BaseModel):
    id: int
    scraper_name: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    duration_sec: int | None
    items_collected: int
    error_message: str | None


class UpdateIntervalBody(BaseModel):
    run_interval_days: int


class ToggleBody(BaseModel):
    enabled: bool
