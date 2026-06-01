"""Cache global de contagem de inscritos por canal (YouTube-only), para search-videos-live e afins."""

from sqlalchemy import BigInteger, Column, DateTime, Double, String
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
    channel_total_views = Column(BigInteger, nullable=True)
    channel_video_count = Column(BigInteger, nullable=True)
    # viewCount / videoCount (YouTube statistics) — baseline da pontuação de outlier
    channel_avg_views = Column(Double(), nullable=True)
    # snippet.defaultLanguage do canal (aba Sobre / metadado oficial)
    channel_default_language = Column(String(8), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<YoutubeChannelSubscriberCache({self.channel_id!r}, subs={self.subscriber_count})>"
