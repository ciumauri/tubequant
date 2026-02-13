"""Model for scraper run history (started_at, status, items_collected, etc)."""
from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class ScraperRun(Base):
    __tablename__ = "scraper_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scraper_name = Column(String(128), nullable=False, index=True)
    status = Column(String(32), nullable=False)  # running | success | failed | skipped
    started_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    duration_sec = Column(Integer, nullable=True)
    items_collected = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)
