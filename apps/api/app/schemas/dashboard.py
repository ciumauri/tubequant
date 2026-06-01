"""Schemas do dashboard (resumo e outliers)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DashboardSummary(BaseModel):
    """Resumo agregado do dashboard do usuário."""

    total_videos: int = 0
    avg_vph: float | None = None
    total_outliers: int = 0
    total_channels: int = 0


class DashboardRefreshResponse(BaseModel):
    """Resposta do refresh manual (scraper + analyzer)."""

    channels_processed: int
    videos_updated: int
    metrics_added: int
    outliers_set: int
    errors: list[str] = []


class OutlierVideoItem(BaseModel):
    """Item de vídeo outlier para a tabela do dashboard."""

    id: str
    title: str | None
    channel_id: str
    channel_title: str | None
    last_vph: float | None
    total_views: int | None
    thumbnail_url: str | None
    published_at: datetime | None

    class Config:
        from_attributes = True


class ScrapedVideoItem(BaseModel):
    """Vídeo raspado do YouTube (exibido no dashboard para leigos)."""

    video_id: str
    title: str | None
    view_count_text: str | None
    view_count: int | None = None  # Número parseado para filtros
    channel_title: str | None
    thumbnail_url: str | None
    source: str
    country: str | None
    scraped_at: datetime | None
    magic_score: int | None = None  # 0-100, calculado a partir de VPH e autoridade do canal
    is_outlier: bool = False  # Video_Views > (Channel_Subscribers * 10)
    is_favorited: bool = False  # Usuário favoritou este outlier (Dia 1)
    is_short: bool = False  # Espelha video_format == "short"
    video_format: str = "long"  # "short" | "long" — definido na extração YouTube
    duration_seconds: int | None = None  # Duração quando conhecida (Data API / scraper)
    channel_id: str | None = None  # ID do canal (UCxxxx), extraído via scraping
    channel_sub_count: int | None = None  # Inscritos do canal, obtido via scraping da página do canal
    published_time_text: str | None = None  # Texto relativo ou ISO (Data API)
    published_at: datetime | None = None  # Data de publicação no YouTube quando conhecida
    outlier_ratio: float | None = None  # views/inscritos (ex: 15.0 = 15x); para badge SUPER OUTLIER / OUTLIER
    category_id: str | None = None  # YouTube categoryId (ex.: 10 = Música), quando vem da Data API
    default_language: str | None = None  # defaultAudioLanguage/defaultLanguage do vídeo
    channel_default_language: str | None = None  # defaultLanguage do canal (Sobre)
    content_language: str | None = None  # ISO 639-1 normalizado (índice discovery)


class SearchVideosLiveResponse(BaseModel):
    """Resposta da busca live com paginação."""

    videos: list[ScrapedVideoItem]
    next_token: str | None = None
    discovery_index_candidates: int | None = Field(
        default=None,
        description="Quantos vídeos enriquecidos foram enviados ao upsert do índice global; None se a resposta não passou pelo pipeline de persistência.",
    )
    discovery_index_write_ok: bool | None = Field(
        default=None,
        description="Se o upsert/recompute do índice global concluiu sem exceção.",
    )
    discovery_index_write_error: str | None = Field(
        default=None,
        description="Mensagem curta quando discovery_index_write_ok é false.",
    )


class KeywordSuggestionItem(BaseModel):
    """Sugestão de keyword long-tail (Motor A)."""

    keyword: str
    volume_score: int        # 0-100, popularidade por autocomplete (posição × frequência)
    trend: str               # "up" | "down" | "stable"
    frequency: int | None = None      # nº de queries Alphabet Soup que retornaram esta keyword
    trends_score: int | None = None   # 0-100 interesse relativo YouTube via Google Trends
    estimated_cpm_usd: str | None = None  # ex: "~$5–$30" quando modo global (US/UK)
    opportunity_score: int | None = None  # 0-100, bônus quando contém palavra de retenção (curiosidade/mistério)


class SuggestKeywordsResponse(BaseModel):
    """Resposta da sugestão de keywords (Alphabet Soup)."""

    keywords: list[KeywordSuggestionItem]


class TrendingSeedsResponse(BaseModel):
    """Tendências reais por região (YouTube Autocomplete). Brasil e Global (US)."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    brasil: list[str] = []
    global_: list[str] = Field(default_factory=list, alias="global")


class ScrapedVideosFilters(BaseModel):
    """Filtros disponíveis para vídeos raspados (países e nichos)."""

    countries: list[str] = []
    sources: list[str] = []


class ScrapedNicheItem(BaseModel):
    """Nicho extraído do scraper (source + contagem de vídeos)."""

    source: str
    video_count: int
    is_subniche: bool = False


class ScrapedSubnicheItem(BaseModel):
    """Subnicho extraído do scraper (source + parent_niche + contagem)."""

    source: str
    parent_niche: str
    video_count: int


class OutlierTitleItem(BaseModel):
    """Item de título outlier para o banco de títulos."""

    id: str
    title: str
    channel_title: str | None
    last_vph: float | None
    total_views: int | None
    published_at: datetime | None
    is_short: bool = False

    class Config:
        from_attributes = True
