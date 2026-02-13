"""Model for scraper scheduler settings (interval, last run, enabled)."""
from sqlalchemy import Boolean, Column, DateTime, Integer, String
from sqlalchemy.sql import func

from app.core.database import Base


class ScraperSettings(Base):
    __tablename__ = "scraper_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scraper_name = Column(String(128), unique=True, nullable=False, index=True)
    run_interval_days = Column(Integer, nullable=False, default=7)
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    is_enabled = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, onupdate=func.now())
