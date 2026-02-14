from sqlalchemy import Boolean, Column, Date, DateTime, Float, BigInteger, ForeignKey, String, UniqueConstraint, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class Channel(Base):
    """Canal do YouTube (global: um registro por canal; vários usuários podem rastrear o mesmo)."""

    __tablename__ = "channels"

    id = Column(String, primary_key=True)  # YouTube Channel ID (ex: UC...)

    title = Column(String, nullable=True)
    thumbnail_url = Column(String, nullable=True)
    custom_url = Column(String, nullable=True)
    sub_count = Column(BigInteger, nullable=True, default=0)
    view_count = Column(BigInteger, nullable=True)
    video_count = Column(BigInteger, nullable=True)
    avg_views_baseline = Column(Float, nullable=True)
    last_updated = Column(DateTime(timezone=True), nullable=True, onupdate=func.now())
    is_deleted = Column(Boolean, nullable=False, default=False)  # True se o canal foi excluído/deletado
    deleted_at = Column(DateTime(timezone=True), nullable=True)  # Data de exclusão
    # Categoria oficial do YouTube (API categoryId). Ver docs/CATEGORIA_VS_NICHO.md — não confundir com Nicho.
    youtube_category_id = Column(Integer, ForeignKey("youtube_categories.id", ondelete="SET NULL"), nullable=True, index=True)

    youtube_category = relationship("YouTubeCategory", foreign_keys=[youtube_category_id])
    videos = relationship("Video", back_populates="channel", cascade="all, delete-orphan")
    metrics_snapshots = relationship(
        "ChannelMetricsSnapshot",
        back_populates="channel",
        cascade="all, delete-orphan",
    )
    user_links = relationship(
        "UserChannel",
        back_populates="channel",
        cascade="all, delete-orphan",
    )


class UserChannel(Base):
    """Vínculo usuário–canal: qual usuário rastreia qual canal."""

    __tablename__ = "user_channels"

    user_id = Column(
        CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    channel_id = Column(
        String, ForeignKey("channels.id", ondelete="CASCADE"), primary_key=True
    )
    # Nicho do canal (segmento do sistema para este usuário). NÃO é a categoria do YouTube.
    # Usado para CPM e recomendações. Ver docs/CATEGORIA_VS_NICHO.md.
    category = Column(String, nullable=True)

    channel = relationship("Channel", back_populates="user_links")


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