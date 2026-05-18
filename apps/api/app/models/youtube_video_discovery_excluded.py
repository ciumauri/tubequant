"""Vídeos removidos manualmente do índice global (não reentram no upsert warm)."""

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class YoutubeVideoDiscoveryExcluded(Base):
    __tablename__ = "youtube_video_discovery_excluded"

    video_id = Column(String(32), primary_key=True)
    excluded_by_user_id = Column(CompatUUID, ForeignKey("users.id"), nullable=True)
    excluded_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
