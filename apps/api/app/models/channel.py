from sqlalchemy import Column, Date, DateTime, Float, BigInteger, ForeignKey, String, UniqueConstraint, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class Channel(Base):
    """Canal do YouTube rastreado pelo usuário."""

    __tablename__ = "channels"

    id = Column(String, primary_key=True)  # YouTube Channel ID (ex: UC...)
    user_id = Column(
        CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    title = Column(String, nullable=True)
    thumbnail_url = Column(String, nullable=True)
    custom_url = Column(String, nullable=True)
    sub_count = Column(BigInteger, nullable=True, default=0)
    view_count = Column(BigInteger, nullable=True)  # Total de views do canal (Data API)
    video_count = Column(BigInteger, nullable=True)  # Quantidade de vídeos publicados
    avg_views_baseline = Column(Float, nullable=True)  # Média de views dos últimos 10–20 vídeos
    category = Column(String, nullable=True)  # Nicho/categoria (ex: Tecnologia, Finanças, Gaming)
    last_updated = Column(DateTime(timezone=True), nullable=True, onupdate=func.now())

    videos = relationship("Video", back_populates="channel", cascade="all, delete-orphan")
    metrics_snapshots = relationship(
        "ChannelMetricsSnapshot",
        back_populates="channel",
        cascade="all, delete-orphan",
    )


class ChannelMetricsSnapshot(Base):
    """Snapshot diário de métricas do canal para crescimento semanal e histórico."""
    __tablename__ = "channel_metrics_snapshots"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    channel_id = Column(String, ForeignKey("channels.id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_date = Column(Date, nullable=False)  # Um registro por canal por dia
    view_count = Column(BigInteger, nullable=False, default=0)
    sub_count = Column(BigInteger, nullable=False, default=0)
    video_count = Column(BigInteger, nullable=True)

    channel = relationship("Channel", back_populates="metrics_snapshots")
    __table_args__ = (UniqueConstraint("channel_id", "snapshot_date", name="uq_channel_snapshot_date"),)
