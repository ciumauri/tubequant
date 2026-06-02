"""
API endpoints para descoberta e análise de canais globais.
"""
import asyncio
from enum import Enum
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.shared.exceptions import DomainException
from app.pro.application.use_cases import (
    SearchChannelsUseCase,
    GetTrendingChannelsUseCase,
    AnalyzeChannelUseCase,
    GetChannelRecommendationsUseCase,
)
from app.utils.hybrid_discovery_order import (
    discovery_upstream_empty,
    get_ordered_enabled_discovery_sources,
    get_resolved_youtube_data_api_key_for_discovery,
)
from app.services.youtube_outlier_discovery import search_outlier_videos_youtube
from app.services.youtube_outlier_scraper_fallback import search_outlier_videos_scraper_fallback
from app.schemas.discovery_feed import DiscoveryFeedResponse, DiscoveryIndexCountryCountsResponse
from app.pro.application.use_cases.get_discovery_feed import (
    FEED_DEFAULT_MIN_PERFORMANCE_VS_CHANNEL,
    FEED_DEFAULT_MIN_Z_SCORE,
    GetDiscoveryFeedUseCase,
)
from app.repositories.youtube_video_discovery_cache_repository import YoutubeVideoDiscoveryCacheRepository

router = APIRouter(prefix="/api/discovery")


class IndexedVideoSortBy(str, Enum):
    relevance = "relevance"
    views = "views"
    published_at = "published_at"
    z_score = "z_score"
    multiplier = "multiplier"
    revenue = "revenue"
    rpm = "rpm"
    vph = "vph"


class IndexedVideoSearchBy(str, Enum):
    topic = "topic"
    title_pattern = "title_pattern"


class IndexedVideoRecency(str, Enum):
    all_time = "all_time"
    year = "year"
    six_months = "6months"
    three_months = "3months"
    month = "month"


class IndexedVideoContentType(str, Enum):
    all = "all"
    video = "video"
    short = "short"


@router.get("/top-outliers", response_model=DiscoveryFeedResponse)
def get_discovery_top_outliers(
    min_z_score: float = Query(
        FEED_DEFAULT_MIN_Z_SCORE,
        ge=0,
        description="Mínimo Z-score vs média do canal; use 0 para não filtrar por Z.",
    ),
    days_ago: Optional[float] = Query(
        None,
        ge=0,
        le=730,
        description="Apenas vídeos publicados nos últimos N dias (published_at no índice). Omitir = sem filtro.",
    ),
    discovered_within_days: Optional[float] = Query(
        None,
        ge=0,
        le=730,
        description="Opcional: entrou no índice (first_seen_at) nos últimos N dias.",
    ),
    q: Optional[str] = Query(None, max_length=200, description="Substring no título (case-insensitive)."),
    subscribers_min: Optional[int] = Query(None, ge=0),
    subscribers_max: Optional[int] = Query(None, ge=0),
    views_min: Optional[int] = Query(None, ge=0),
    views_max: Optional[int] = Query(None, ge=0),
    multiplier_min: Optional[float] = Query(None, ge=0),
    multiplier_max: Optional[float] = Query(None, ge=0),
    country: Optional[str] = Query(
        None,
        min_length=2,
        max_length=8,
        description="País do canal (origem do criador, snippet.country). Não é a região gl= da busca warm.",
    ),
    content_type: IndexedVideoContentType = Query(
        IndexedVideoContentType.all,
        description="Filtrar por Shorts vs vídeo longo.",
    ),
    duration_minutes_from: Optional[float] = Query(
        None,
        ge=0,
        description="Duração mínima do vídeo em minutos (requer duration_seconds no índice).",
    ),
    duration_minutes_to: Optional[float] = Query(
        None,
        ge=0,
        description="Duração máxima do vídeo em minutos.",
    ),
    exclude_music: bool = Query(True, description="Excluir categoria Música (10) e canais Topic."),
    sort_by: IndexedVideoSortBy = Query(
        IndexedVideoSortBy.z_score,
        description="Ordenação do feed indexado.",
    ),
    monetization: Optional[bool] = Query(
        None,
        description="Se true, só vídeos com sinais heurísticos de monetização (views, duração).",
    ),
    faceless_only: bool = Query(
        False,
        description="Só vídeos com is_faceless=true no índice (classificação na ingestão/job).",
    ),
    revenue_from: Optional[float] = Query(None, ge=0),
    revenue_to: Optional[float] = Query(None, ge=0),
    rpm_from: Optional[float] = Query(None, ge=0),
    rpm_to: Optional[float] = Query(None, ge=0),
    authenticity: Optional[str] = Query(
        None,
        description="Autenticidade por Z-score: high | general | low.",
    ),
    exclude_niche: List[str] = Query(
        default_factory=list,
        description="Palavras a excluir do título (categorias avançadas).",
    ),
    include_category_keyword: List[str] = Query(
        default_factory=list,
        alias="include_category_keyword",
        description="Palavras-chave de categorias selecionadas (OR no título).",
    ),
    language: List[str] = Query(
        default_factory=list,
        description="Idiomas do conteúdo (ISO 639-1: pt, en, es, …). Repetir o parâmetro para OR.",
    ),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=50_000, description="Paginação (skip)."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Feed instantâneo a partir do índice global ``youtube_video_discovery_cache``.

    O conteúdo é **compartilhado por todos os usuários autenticados** (não há outliers “por
    usuário” neste endpoint). O JWT serve apenas para exigir sessão.

    Para outliers só dos canais que **este** usuário rastreia, ver ``GET /api/dashboard/outliers``.
    As pesquisas no Explorador de vídeo só exibem os resultados a quem pesquisa; o índice global
    pode ser alimentado por essas buscas e por jobs do sistema.
    """
    shorts_only: bool | None
    if content_type == IndexedVideoContentType.short:
        shorts_only = True
    elif content_type == IndexedVideoContentType.video:
        shorts_only = False
    else:
        shorts_only = None
    dur_min_sec = (
        int(float(duration_minutes_from) * 60)
        if duration_minutes_from is not None and float(duration_minutes_from) > 0
        else None
    )
    dur_max_sec = (
        int(float(duration_minutes_to) * 60)
        if duration_minutes_to is not None and float(duration_minutes_to) > 0
        else None
    )
    auth = (authenticity or "").strip().lower() or None
    if auth is not None and auth not in ("high", "general", "low"):
        raise HTTPException(
            status_code=400,
            detail="authenticity deve ser high, general ou low",
        )
    ex_kw = [x.strip() for x in exclude_niche if (x or "").strip()]
    inc_kw = [x.strip() for x in include_category_keyword if (x or "").strip()]
    lang_kw = [x.strip() for x in language if (x or "").strip()]
    eff_mult_min = None
    if multiplier_min is not None:
        eff_mult_min = float(multiplier_min)
        if eff_mult_min <= 0:
            eff_mult_min = None
    eff_z_min = float(min_z_score) if min_z_score > 0 else None
    # Feed curado: performance vs média do canal (YouTube viewCount÷videoCount), filtrado no SQL.
    eff_perf_min: float | None = None
    if eff_z_min is not None and eff_z_min >= FEED_DEFAULT_MIN_Z_SCORE:
        eff_perf_min = FEED_DEFAULT_MIN_PERFORMANCE_VS_CHANNEL
    return GetDiscoveryFeedUseCase(db).execute(
        min_z_score=eff_z_min if eff_z_min is not None else 0.0,
        days_ago=days_ago,
        discovered_within_days=discovered_within_days,
        limit=limit,
        offset=offset,
        q=q,
        subscribers_min=subscribers_min,
        subscribers_max=subscribers_max,
        views_min=views_min,
        views_max=views_max,
        multiplier_min=eff_mult_min,
        multiplier_max=multiplier_max,
        performance_vs_channel_min=eff_perf_min,
        country=(country or "").strip().upper() or None,
        shorts_only=shorts_only,
        duration_seconds_min=dur_min_sec,
        duration_seconds_max=dur_max_sec,
        exclude_music=exclude_music,
        sort_by=sort_by.value,
        monetization_only=monetization is True,
        faceless_only=faceless_only,
        revenue_from=revenue_from,
        revenue_to=revenue_to,
        rpm_from=rpm_from,
        rpm_to=rpm_to,
        authenticity=auth,
        exclude_title_keywords=ex_kw or None,
        include_title_keywords=inc_kw or None,
        content_languages=lang_kw or None,
    )


@router.get("/index-country-counts", response_model=DiscoveryIndexCountryCountsResponse)
def get_discovery_index_country_counts(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Contagens por país no índice **global** ``youtube_video_discovery_cache`` (leitura SQL).

    Mesmos totais para qualquer usuário autenticado; o JWT só protege o endpoint.
    """
    total, by_country = YoutubeVideoDiscoveryCacheRepository(db).count_index_by_country()
    return DiscoveryIndexCountryCountsResponse(total_indexed=total, by_country=by_country)


@router.get("/videos")
async def search_discovery_videos(
    q: Optional[str] = Query(None, description="Palavra-chave (opcional). Sem q, usa vídeos em alta da região."),
    search_by: IndexedVideoSearchBy = Query(IndexedVideoSearchBy.topic, description="Reservado; filtro é sempre título via q na API YouTube"),
    sort_by: IndexedVideoSortBy = Query(IndexedVideoSortBy.multiplier),
    sort_order: str = Query("desc"),
    recency: IndexedVideoRecency = Query(IndexedVideoRecency.all_time),
    content_type: IndexedVideoContentType = Query(
        IndexedVideoContentType.all,
        description="video | short | all. Short = detetado por #shorts/#short no título ou início da descrição (API não expõe 9:16).",
    ),
    region_code: str = Query("BR", description="Região YouTube (chart=mostPopular / search)"),
    subscribers_from: Optional[int] = Query(None, ge=0),
    subscribers_to: Optional[int] = Query(None, ge=0),
    views_from: Optional[int] = Query(None, ge=0),
    views_to: Optional[int] = Query(None, ge=0),
    multiplier_from: Optional[float] = Query(None, ge=0, description="Mínimo views÷inscritos (ex.: 5 = 5 views por inscrito)"),
    multiplier_to: Optional[float] = Query(None, ge=0),
    outliers_only: bool = Query(
        True,
        description="Se true, só vídeos com views÷inscritos acima do mínimo (padrão 2× se multiplier_from omitido)",
    ),
    exclude_niche: List[str] = Query(default_factory=list, description="Não aplicado na API YouTube; listado em meta.ignored_filter_params"),
    from_: int = Query(0, alias="from", ge=0, le=500_000),
    size: int = Query(20, ge=1, le=50),
    monetization: Optional[bool] = Query(None),
    revenue_from: Optional[float] = Query(None, ge=0),
    revenue_to: Optional[float] = Query(None, ge=0),
    rpm_from: Optional[float] = Query(None, ge=0),
    rpm_to: Optional[float] = Query(None, ge=0),
    language: List[str] = Query(default_factory=list),
    classification_quality: Optional[str] = Query(None),
    classification_is_faceless: Optional[bool] = Query(None),
    duration_minutes_from: Optional[float] = Query(None, ge=0),
    duration_minutes_to: Optional[float] = Query(None, ge=0),
    exclude_music: bool = Query(
        True,
        description="Se true, afasta clips musicais curtos (≤~10 min): categoria Music, Topic, VEVO, títulos tipo letra/official; mixes longos não são filtrados por título",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista vídeos “outlier” em tempo real.

    A **ordem e ativação** das fontes seguem Configuração > Dados Híbridos (YouTube Data API,
    yt-dlp, Playwright). Sem config salva, ordem legada: API (BYOK ou ``YOUTUBE_API_KEY``) →
    scraper HTML → mesma raspagem para Playwright até haver implementação dedicada.

    Em cada fonte: exceção ou pool vazio na origem (``raw_video_candidates`` = 0) passa à seguinte.
    Com **YouTube Data API desligado** em Híbridos, não usa chave do servidor para essa fonte.
    """
    so = (sort_order or "desc").strip().lower()
    if so not in ("asc", "desc"):
        raise HTTPException(status_code=400, detail="sort_order deve ser asc ou desc")
    if classification_quality is not None and classification_quality not in (
        "positive",
        "neutral",
        "negative",
    ):
        raise HTTPException(
            status_code=400,
            detail="classification_quality deve ser positive, neutral ou negative",
        )

    region = region_code.strip().upper()[:2] if region_code else "BR"

    sources = get_ordered_enabled_discovery_sources(db, current_user)
    if not sources:
        raise HTTPException(
            status_code=503,
            detail=(
                "Nenhuma fonte ativa para descoberta em Configuração > Dados Híbridos. "
                "Ative YouTube Data API, yt-dlp ou Playwright e defina a ordem de prioridade."
            ),
        )

    outlier_kw = dict(
        q=q,
        sort_by=sort_by.value,  # type: ignore[arg-type]
        sort_order=so,
        recency=recency.value,  # type: ignore[arg-type]
        content_type=content_type.value,  # type: ignore[arg-type]
        region_code=region,
        subscribers_from=subscribers_from,
        subscribers_to=subscribers_to,
        views_from=views_from,
        views_to=views_to,
        multiplier_from=multiplier_from,
        multiplier_to=multiplier_to,
        outliers_only=outliers_only,
        offset=from_,
        size=size,
        monetization=monetization,
        revenue_from=revenue_from,
        revenue_to=revenue_to,
        rpm_from=rpm_from,
        rpm_to=rpm_to,
        languages=list(language),
        classification_quality=classification_quality,
        classification_is_faceless=classification_is_faceless,
        duration_minutes_from=duration_minutes_from,
        duration_minutes_to=duration_minutes_to,
        exclude_niche_keywords=list(exclude_niche),
        exclude_music=exclude_music,
    )

    attempt_notes: list[str] = []
    last_error: str | None = None

    try:
        n = len(sources)
        for i, src in enumerate(sources):
            out: dict | None = None
            try:
                if src == "youtube_api":
                    key_pair = get_resolved_youtube_data_api_key_for_discovery(db, current_user)
                    if not key_pair:
                        attempt_notes.append(
                            "youtube_api: sem chave (configure em Dados Híbridos ou YOUTUBE_API_KEY no servidor)"
                        )
                        continue
                    api_key, key_source = key_pair
                    out = await search_outlier_videos_youtube(api_key=api_key, **outlier_kw)
                    if isinstance(out, dict) and "meta" in out:
                        out["meta"]["youtube_key_source"] = key_source
                        out["meta"]["discovery_source_used"] = "youtube_api"
                elif src in ("ytdlp", "playwright"):
                    out = await asyncio.to_thread(
                        search_outlier_videos_scraper_fallback,
                        db,
                        user_id=str(current_user.id),
                        **outlier_kw,
                    )
                    if isinstance(out, dict) and "meta" in out:
                        out["meta"]["youtube_key_source"] = "scraper_fallback"
                        out["meta"]["discovery_source_used"] = src
                else:
                    attempt_notes.append(f"{src}: fonte desconhecida")
                    continue
            except Exception as e:
                last_error = str(e)
                attempt_notes.append(f"{src}: {last_error}")
                if i < n - 1:
                    continue
                raise HTTPException(
                    status_code=503,
                    detail="; ".join(attempt_notes),
                )

            assert out is not None
            if not discovery_upstream_empty(out) or i == n - 1:
                return JSONResponse(
                    content=out,
                    headers={
                        "Cache-Control": "no-store, no-cache, must-revalidate",
                        "Pragma": "no-cache",
                    },
                )
            attempt_notes.append(f"{src}: nenhum candidato bruto; tentando próxima fonte")

        raise HTTPException(
            status_code=503,
            detail="; ".join(attempt_notes)
            or (last_error or "Não foi possível obter resultados de descoberta."),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search", response_model=List[dict])
async def search_channels(
    q: str = Query(..., description="Palavra-chave para busca"),
    min_subscribers: int = Query(10000, description="Mínimo de inscritos"),
    max_subscribers: Optional[int] = Query(None, description="Máximo de inscritos"),
    country: str = Query("BR", description="Código do país"),
    max_results: int = Query(50, description="Máximo de resultados"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Busca canais globais por palavra-chave.
    Ajuda a descobrir canais performáticos em nichos específicos.
    """
    try:
        use_case = SearchChannelsUseCase(db)
        return await use_case.execute(
            user=current_user,
            q=q,
            max_results=max_results,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            country=country,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/trending", response_model=List[dict])
async def get_trending(
    category_id: Optional[str] = Query(None, description="ID da categoria (opcional)"),
    country: str = Query("BR", description="Código do país"),
    max_results: int = Query(50, description="Máximo de resultados"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Busca canais em alta/trending.
    Útil para descobrir tendências e canais crescendo rapidamente.
    """
    try:
        use_case = GetTrendingChannelsUseCase(db)
        return await use_case.execute(
            user=current_user,
            category_id=category_id,
            country=country,
            max_results=max_results,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/analyze/{channel_id}", response_model=dict)
async def analyze_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Análise detalhada do desempenho de um canal específico.
    Fornece métricas avançadas para decisão de rastreamento.
    """
    try:
        use_case = AnalyzeChannelUseCase(db)
        return await use_case.execute(user=current_user, channel_id=channel_id)
    except DomainException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/niches", response_model=List[dict])
async def get_popular_niches(
    country: str = Query("BR", description="Código do país"),
    current_user: User = Depends(get_current_user),
):
    """
    Retorna nichos populares baseados em categorias do YouTube.
    Ajuda a identificar mercados promissores.
    """
    # Categorias populares no Brasil (baseado em YouTube Data API)
    popular_categories = [
        {"id": "1", "name": "Film & Animation", "description": "Filmes e animação"},
        {"id": "2", "name": "Autos & Vehicles", "description": "Automóveis e veículos"},
        {"id": "10", "name": "Music", "description": "Música"},
        {"id": "15", "name": "Pets & Animals", "description": "Pets e animais"},
        {"id": "17", "name": "Sports", "description": "Esportes"},
        {"id": "19", "name": "Travel & Events", "description": "Viagens e eventos"},
        {"id": "20", "name": "Gaming", "description": "Games"},
        {"id": "22", "name": "People & Blogs", "description": "Pessoas e blogs"},
        {"id": "23", "name": "Comedy", "description": "Comédia"},
        {"id": "24", "name": "Entertainment", "description": "Entretenimento"},
        {"id": "25", "name": "News & Politics", "description": "Notícias e política"},
        {"id": "26", "name": "Howto & Style", "description": "Como fazer e estilo"},
        {"id": "27", "name": "Education", "description": "Educação"},
        {"id": "28", "name": "Science & Technology", "description": "Ciência e tecnologia"},
        {"id": "29", "name": "Nonprofits & Activism", "description": "ONGs e ativismo"},
    ]
    
    return popular_categories


@router.get("/recommendations", response_model=List[dict])
async def get_channel_recommendations(
    niche: str = Query(..., description="Nicho de interesse"),
    min_subscribers: int = Query(10000, description="Mínimo de inscritos"),
    max_subscribers: Optional[int] = Query(None, description="Máximo de inscritos"),
    country: str = Query("BR", description="Código do país"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Recomendações personalizadas de canais baseadas no nicho.
    Combina busca por palavra-chave com filtros avançados.
    """
    try:
        use_case = GetChannelRecommendationsUseCase(db)
        return await use_case.execute(
            user=current_user,
            niche=niche,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            country=country,
            top_n=10,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
