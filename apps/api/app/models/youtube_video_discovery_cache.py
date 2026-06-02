"""Cache global de vídeos descobertos via busca live (base para Tier 2 / outlier index)."""

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Double, Integer, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class YoutubeVideoDiscoveryCache(Base):
    """
    Uma linha por video_id. Atualizado quando a busca live devolve vídeos já enriquecidos
    (views + inscritos quando disponível). outlier_score = views/subscribers ou NULL.

    Índice **global da plataforma** (sem user_id): todos os usuários autenticados leem o mesmo pool
    em ``GET /api/discovery/top-outliers``.
    """

    __tablename__ = "youtube_video_discovery_cache"

    video_id = Column(String(32), primary_key=True)
    channel_id = Column(String(64), nullable=True)
    channel_title = Column(String(256), nullable=True)
    title = Column(Text(), nullable=True)
    thumbnail_url = Column(String(512), nullable=True)
    view_count = Column(BigInteger(), nullable=True)
    subscriber_count = Column(BigInteger(), nullable=True)
    outlier_score = Column(Double(), nullable=True)
    is_short = Column(Boolean(), nullable=False, default=False)
    video_format = Column(String(8), nullable=False, default="long", index=True)
    duration_seconds = Column(Integer(), nullable=True)
    category_id = Column(String(16), nullable=True)
    # País do canal (snippet.country), não região gl= da busca warm
    country = Column(String(8), nullable=True)
    # Idioma do conteúdo (defaultAudioLanguage / heurística de título / país do canal)
    content_language = Column(String(8), nullable=True)
    # Classificado na ingestão / job (heurística rica ou PicoClaw). NULL = pendente.
    is_faceless = Column(Boolean(), nullable=True, index=True)
    last_query_label = Column(String(128), nullable=True)
    last_metrics_refresh_at = Column(DateTime(timezone=True), nullable=True)
    outlier_z_score = Column(Double(), nullable=True)
    # Média de views do canal (YouTube viewCount÷videoCount) ou LOO no índice se indisponível.
    loo_mean_views = Column(Double(), nullable=True)
    # views do vídeo ÷ média do canal (performance_vs_channel).
    performance_vs_channel = Column(Double(), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    first_seen_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:
        return f"<YoutubeVideoDiscoveryCache({self.video_id!r}, outlier={self.outlier_score})>"
