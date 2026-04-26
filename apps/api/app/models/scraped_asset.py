"""Cache de metadados de B-roll obtidos por scraper (fontes sem API)."""
from sqlalchemy import Column, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.core.database import Base


class ScrapedAsset(Base):
    __tablename__ = "scraped_assets"
    __table_args__ = (
        UniqueConstraint("source_id", "query_normalized", name="uq_scraped_assets_source_query"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(String(32), nullable=False, index=True)
    query_normalized = Column(String(512), nullable=False, index=True)
    source_page_url = Column(Text, nullable=True)
    public_url = Column(Text, nullable=False)
    storage_path = Column(Text, nullable=True)
    duration_sec = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
