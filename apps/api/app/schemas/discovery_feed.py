"""Resposta do feed de discovery persistido — índice global (sem escopo por usuário)."""

from pydantic import BaseModel, Field


class DiscoveryFeedVideoStats(BaseModel):
    views: int | None = None
    z_score: float | None = Field(None, description="Desvios padrão acima da média de views do canal (amostra discovery)")
    performance_multiplier: float | None = Field(None, description="views ÷ inscritos (quando disponível)")
    is_explosive: bool = Field(False, description="Z-score acima do limiar de anomalia forte")


class DiscoveryFeedChannelBaseline(BaseModel):
    mean_view_count: float
    std_view_count: float | None = None
    sample_n: int


class DiscoveryFeedItem(BaseModel):
    video_id: str
    title: str | None = None
    thumbnail: str | None = None
    channel_id: str | None = None
    channel: str | None = None
    stats: DiscoveryFeedVideoStats
    channel_baseline: DiscoveryFeedChannelBaseline | None = None


class DiscoveryFeedMeta(BaseModel):
    min_z_score: float
    days_ago: float | None = None
    count: int
    offset: int = 0
    limit: int = 50
    has_more: bool = False


class DiscoveryFeedResponse(BaseModel):
    """Itens do índice compartilhado ``youtube_video_discovery_cache``."""

    items: list[DiscoveryFeedItem]
    meta: DiscoveryFeedMeta


class DiscoveryIndexCountryCountsResponse(BaseModel):
    """Agregação global do índice (mesmos totais para qualquer usuário autenticado)."""

    total_indexed: int = Field(..., ge=0, description="Total de vídeos na tabela youtube_video_discovery_cache")
    by_country: dict[str, int] = Field(
        default_factory=dict,
        description="ISO alpha-2 (maiúsculas) → contagens só onde country está preenchido",
    )
