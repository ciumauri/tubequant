"""Repository for scraper_settings table."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.scraper_settings import ScraperSettings


class ScraperSettingsRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_name(self, scraper_name: str) -> ScraperSettings | None:
        stmt = select(ScraperSettings).where(ScraperSettings.scraper_name == scraper_name)
        return self.db.scalar(stmt)

    def create_default_if_missing(
        self, scraper_name: str, interval_days: int = 7
    ) -> ScraperSettings:
        row = self.get_by_name(scraper_name)
        if row:
            return row
        row = ScraperSettings(
            scraper_name=scraper_name,
            run_interval_days=interval_days,
            last_run_at=None,
            is_enabled=True,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def update_last_run(self, scraper_name: str, at: datetime) -> None:
        row = self.get_by_name(scraper_name)
        if row:
            row.last_run_at = at
            self.db.commit()
            self.db.refresh(row)

    def update_interval(self, scraper_name: str, days: int) -> ScraperSettings | None:
        row = self.get_by_name(scraper_name)
        if not row:
            return None
        row.run_interval_days = days
        self.db.commit()
        self.db.refresh(row)
        return row

    def toggle(self, scraper_name: str, enabled: bool) -> ScraperSettings | None:
        row = self.get_by_name(scraper_name)
        if not row:
            return None
        row.is_enabled = enabled
        self.db.commit()
        self.db.refresh(row)
        return row

    def list_all(self) -> list[ScraperSettings]:
        stmt = select(ScraperSettings).order_by(ScraperSettings.scraper_name)
        return list(self.db.scalars(stmt).all())
