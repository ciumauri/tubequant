"""Resposta do feed de discovery persistido (leitura rápida do cache)."""

from pydantic import BaseModel, Field


class DiscoveryFeedVideoStats(BaseModel):
    views: int | None = None
    z_score: float | None = Field(None, description="Desvios padrão acima da média de views do canal (amostra discovery)")
    performance_multiplier: float | None = Field(None, description="views ÷ inscritos (quando disponível)")
    is_explosive: bool = Field(False, description="Z-score acima do limiar de anomalia forte")


class DiscoveryFeedItem(BaseModel):
    video_id: str
    title: str | None = None
    thumbnail: str | None = None
    channel_id: str | None = None
    channel: str | None = None
    stats: DiscoveryFeedVideoStats


class DiscoveryFeedMeta(BaseModel):
    min_z_score: float
    days_ago: float | None = None
    count: int


class DiscoveryFeedResponse(BaseModel):
    items: list[DiscoveryFeedItem]
    meta: DiscoveryFeedMeta
