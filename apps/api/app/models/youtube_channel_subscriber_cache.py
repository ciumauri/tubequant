"""Cache global de contagem de inscritos por canal (YouTube-only), para search-videos-live e afins."""

from sqlalchemy import BigInteger, Column, DateTime, String
from sqlalchemy.sql import func

from app.core.database import Base


class YoutubeChannelSubscriberCache(Base):
    """
    Uma linha por channel_id. Atualizado sempre que obtemos inscritos via Data API ou scrape.
    subscriber_count NULL = contador oculto / desconhecido (não insistir na API até expirar TTL).
    """

    __tablename__ = "youtube_channel_subscriber_cache"

    channel_id = Column(String(64), primary_key=True)
    subscriber_count = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<YoutubeChannelSubscriberCache({self.channel_id!r}, subs={self.subscriber_count})>"
