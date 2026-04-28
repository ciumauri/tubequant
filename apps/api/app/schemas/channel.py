from datetime import datetime
from pydantic import BaseModel, Field


class ChannelCreate(BaseModel):
    """Payload para adicionar um canal (ID do YouTube ou handle @nome)."""

    channel_id: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="YouTube Channel ID (UC...) ou handle (ex: @codigofontetv ou codigofontetv)",
    )
    category: str | None = Field(None, max_length=80, description="Nicho/categoria (ex: Tecnologia, Finanças)")

    class Config:
        json_schema_extra = {"example": {"channel_id": "UC_x5XG1OV2P6uZZ5FSM9Ttw", "category": "Tecnologia"}}


class ChannelUpdate(BaseModel):
    """Payload para atualizar canal (categoria)."""

    category: str | None = Field(None, max_length=80, description="Nicho/categoria")


class ChannelResponse(BaseModel):
    id: str
    user_id: str
    title: str | None
    thumbnail_url: str | None
    custom_url: str | None
    sub_count: int | None
    view_count: int | None
    video_count: int | None
    avg_views_baseline: float | None
    category: str | None = None
    last_updated: datetime | None
    # Crescimento 7 dias (snapshots); None se ainda não houver histórico
    views_gained_7d: int | None = None
    subscribers_gained_7d: int | None = None
    # Estimativa de ganhos mensais USD (min, max)
    estimated_earnings_min_usd: float | None = None
    estimated_earnings_max_usd: float | None = None

    class Config:
        from_attributes = True


class ChannelsListResponse(BaseModel):
    """Resposta paginada da listagem de canais do usuário."""

    items: list[ChannelResponse]
    total: int
    limit: int
    offset: int


# ----- Motor D: Channel Modeler (Modelagem Profunda de Canal) -----


class ChannelModelRequest(BaseModel):
    """Payload para modelar um canal: URL ou ID do YouTube."""

    channel_url_or_id: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="URL do canal (youtube.com/channel/..., youtube.com/@handle) ou ID (UC...)",
    )


class ChannelModelResponse(BaseModel):
    """Raio-X do canal: pilares, tendência, vídeos top e ideias de títulos."""

    channel_id: str
    channel_title: str
    channel_thumbnail_url: str
    channel_description: str = ""
    channel_topic_categories: list[str] = []
    total_videos_analyzed: int
    top_videos: list[dict]
    pillars: list[dict]
    trend: str
    suggested_titles: list[str]
    channel_subscriber_count: int | None = None
    channel_video_count: int | None = None
    channel_view_count: int | None = None


class ChannelStrategyRequest(BaseModel):
    """Payload para gerar 3 títulos que misturam os pilares do canal."""

    pillar_labels: list[str] = Field(
        ...,
        min_length=1,
        max_length=10,
        description="Lista de nomes dos top assuntos (ex: ['Opentelemetry', 'Prática'])",
    )
    channel_title: str | None = Field(None, max_length=200, description="Nome do canal para contexto")


class ChannelStrategyResponse(BaseModel):
    """Resposta com 3 títulos sugeridos que misturam os pilares."""

    suggested_strategy_titles: list[str]
