"""Vídeo raspado do YouTube (scraper real, sem API oficial)."""
from sqlalchemy import Column, String, DateTime, Text, Integer
from sqlalchemy.sql import func

from app.core.database import Base


class ScrapedYouTubeVideo(Base):
    """Registro de vídeo extraído pelo scraper (página de busca, etc.)."""
    __tablename__ = "scraped_youtube_videos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    video_id = Column(String(16), nullable=False, index=True)
    title = Column(Text(), nullable=True)
    view_count_text = Column(String(64), nullable=True)  # ex.: "1,2 mi de visualizações"
    channel_title = Column(String(256), nullable=True)
    source = Column(String(64), nullable=False, default="search")  # ex.: search_trending
