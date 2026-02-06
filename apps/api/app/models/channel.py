from sqlalchemy import Column, String, DateTime, Float, BigInteger, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class Channel(Base):
    """Canal do YouTube rastreado pelo usuário."""
    __tablename__ = "channels"

    id = Column(String, primary_key=True)  # YouTube Channel ID (ex: UC...)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    title = Column(String, nullable=True)
    thumbnail_url = Column(String, nullable=True)
    custom_url = Column(String, nullable=True)
    sub_count = Column(BigInteger, nullable=True, default=0)
    avg_views_baseline = Column(Float, nullable=True)  # Média de views dos últimos 10–20 vídeos
    last_updated = Column(DateTime(timezone=True), nullable=True, onupdate=func.now())

    videos = relationship("Video", back_populates="channel", cascade="all, delete-orphan")
