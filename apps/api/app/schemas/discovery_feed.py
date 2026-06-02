"""Resposta do feed de discovery persistido — índice global (sem escopo por usuário)."""

from datetime import datetime

from pydantic import BaseModel, Field


class DiscoveryFeedVideoStats(BaseModel):
    views: int | None = None
    z_score: float | None = Field(
        None,
        description="Desempenho vs média do canal (YouTube); desvio estimado em unidades de dispersão",
    )
    performance_multiplier: float | None = Field(
        None,
        description="views ÷ média de views do canal (YouTube viewCount/videoCount)",
    )
    is_explosive: bool = Field(False, description="Z-score acima do limiar de anomalia forte")


class DiscoveryFeedChannelBaseline(BaseModel):
    mean_view_count: float
    std_view_count: float | None = None
    sample_n: int | None = Field(None, description="Reservado; média vem do YouTube (viewCount÷videoCount)")


class DiscoveryFeedItem(BaseModel):
    video_id: str
    title: str | None = None
    thumbnail: str | None = None
    channel_id: str | None = None
    channel: str | None = None
    video_format: str = Field(
        "long",
        description='Formato na extração: "short" (Short / vertical short-form) ou "long".',
    )
    duration_seconds: int | None = Field(
        None,
        description="Duração em segundos quando conhecida na ingestão.",
    )
    published_at: datetime | None = None
    channel_subscriber_count: int | None = Field(
        None,
        description="Inscritos do canal no índice (para validar views÷inscritos).",
    )
    stats: DiscoveryFeedVideoStats
    channel_baseline: DiscoveryFeedChannelBaseline | None = None
    country: str | None = Field(None, description="País do canal (ISO) no índice")
    content_language: str | None = Field(
        None,
        description="Idioma do conteúdo (ISO 639-1 normalizado: pt, en, es, …).",
    )
    is_faceless: bool | None = Field(
        None,
        description="Classificação persistida na ingestão (NULL = pendente).",
    )


class DiscoveryFeedMeta(BaseModel):
    min_z_score: float
    days_ago: float | None = None
    count: int
    offset: int = 0
    limit: int = 50
    has_more: bool = False
    published_at_missing_in_index: int | None = Field(
        None,
        description="Com filtro de período: vídeos no índice sem published_at (excluídos do filtro).",
    )
    faceless_unclassified_in_index: int | None = Field(
        None,
        description="Com faceless_only: vídeos no índice ainda sem classificação (is_faceless NULL).",
    )


class DiscoveryFeedResponse(BaseModel):
    """Itens do índice compartilhado ``youtube_video_discovery_cache``."""

    items: list[DiscoveryFeedItem]
    meta: DiscoveryFeedMeta


class DiscoveryIndexCountryCountsResponse(BaseModel):
    """Agregação global do índice (mesmos totais para qualquer usuário autenticado)."""

    total_indexed: int = Field(..., ge=0, description="Total de vídeos na tabela youtube_video_discovery_cache")
    by_country: dict[str, int] = Field(
        default_factory=dict,
        description="ISO alpha-2 do país do canal → contagens onde country está preenchido",
    )
