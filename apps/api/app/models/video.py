from sqlalchemy import Column, String, DateTime, Float, BigInteger, Boolean, ForeignKey, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Video(Base):
    """Vídeo do YouTube; last_vph e is_outlier atualizados pelo worker."""
    __tablename__ = "videos"

    id = Column(String, primary_key=True)  # YouTube Video ID
    channel_id = Column(String, ForeignKey("channels.id", ondelete="CASCADE"), nullable=False, index=True)

    title = Column(String, nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    thumbnail_url = Column(String, nullable=True)
    last_vph = Column(Float, nullable=True)  # Último Views Per Hour
    total_views = Column(BigInteger, nullable=True, default=0)
    is_outlier = Column(Boolean, nullable=False, default=False)  # True se VPH > 3x média do canal
    is_short = Column(Boolean, nullable=False, default=False)  # True se for Short (#short, #shorts no título)

    channel = relationship("Channel", back_populates="videos")
    metrics_history = relationship("MetricsHistory", back_populates="video", cascade="all, delete-orphan")


class MetricsHistory(Base):
    """Histórico de view_count por vídeo para cálculo de VPH."""
    __tablename__ = "metrics_history"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    video_id = Column(String, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    view_count = Column(BigInteger, nullable=False)
    collected_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    video = relationship("Video", back_populates="metrics_history")
