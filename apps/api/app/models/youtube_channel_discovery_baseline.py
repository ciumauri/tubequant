"""Baseline de views por canal (amostra a partir do índice discovery)."""

from sqlalchemy import Column, DateTime, Double, Integer, String
from sqlalchemy.sql import func

from app.core.database import Base


class YoutubeChannelDiscoveryBaseline(Base):
    """
    Estatística agregada por canal: média (e desvio) das N maiores view_count
    presentes na tabela youtube_video_discovery_cache (N até 5).
    """

    __tablename__ = "youtube_channel_discovery_baseline"

    channel_id = Column(String(64), primary_key=True)
    mean_view_count = Column(Double(), nullable=False)
    std_view_count = Column(Double(), nullable=True)
    sample_n = Column(Integer(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
