"""Endpoints do dashboard: resumo, outliers, refresh manual e exportação."""

from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.dashboard import (
    DashboardSummary,
    OutlierVideoItem,
    DashboardRefreshResponse,
    OutlierTitleItem,
    ScrapedVideoItem,
    ScrapedVideosFilters,
    ScrapedNicheItem,
    ScrapedSubnicheItem,
    SearchVideosLiveResponse,
    SuggestKeywordsResponse,
    KeywordSuggestionItem,
    TrendingSeedsResponse,
)
from app.pro.application.use_cases import (
    GetScrapedVideosUseCase,
    GetScrapedVideosFiltersUseCase,
    GetScrapedNichesUseCase,
    GetScrapedSubnichesUseCase,
)
from app.core.config import settings
from app.core.database import get_db
from app.utils.youtube_api import get_user_youtube_api_key

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/scraped-videos", response_model=list[ScrapedVideoItem], deprecated=True)
def get_scraped_videos(
    limit: int = 80,
    niche: str | None = None,
    subniche: str | None = None,
    country: str | None = None,
    search: str | None = None,
    sort: str = "recent",
    launch_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Vídeos raspados do YouTube. Filtros: country, niche, subniche, search (título/canal).
    sort: recent (mais recentes) | title (título A-Z).
    launch_id: opcional, para contexto de validação Dia 1 (retorna is_favorited).
    """
    use_case = GetScrapedVideosUseCase(db)
    return use_case.execute(
        limit=limit,
        niche=niche,
        subniche=subniche,
        country=country,
        search=search,
        sort=sort,
        launch_id=launch_id,
        user_id=str(current_user.id),
    )


@router.get("/scraped-videos/filters", response_model=ScrapedVideosFilters)
def get_scraped_videos_filters(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista países e nichos/sources disponíveis para filtrar vídeos raspados."""
    use_case = GetScrapedVideosFiltersUseCase(db)
    return use_case.execute()


@router.get("/scraped-videos/niches", response_model=list[ScrapedNicheItem], deprecated=True)
def get_scraped_niches(
    db: Session = Depends(get_db),
):
    """Apenas nichos principais extraídos do scraper (sem "›")."""
    use_case = GetScrapedNichesUseCase(db)
    return use_case.execute()


@router.get("/scraped-videos/subniches", response_model=list[ScrapedSubnicheItem], deprecated=True)
def get_scraped_subniches(
    db: Session = Depends(get_db),
):
    """Apenas subnichos extraídos do scraper (com "›")."""
    use_case = GetScrapedSubnichesUseCase(db)
    return use_case.execute()


@router.get("/search-videos-live", response_model=SearchVideosLiveResponse)
def search_videos_live(
    q: str | None = None,
    country: str | None = None,
    limit: int = 50,
    continuation: str | None = None,
    search_type: str | None = None,
    min_views: int | None = None,
    max_views: int | None = None,
    date_range: str | None = None,
    sort_by: str | None = None,
    channel_size: str | None = None,
    launch_id: str | None = None,
    global_mode: bool = False,
    outliers_only: bool = False,
    recent_scan: bool = False,
    exclude_music: bool = False,
    subscribers_min: int | None = None,
    subscribers_max: int | None = None,
    multiplier_min: float | None = None,
    multiplier_max: float | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Busca vídeos no YouTube em tempo real. Ordem das fontes: Configuração > Dados Híbridos
    (YouTube Data API, yt-dlp, Playwright); sem config salva, tenta API e depois raspagem HTML.
    global_mode=True: foca EUA/UK (country=US), resultados alto CPM.
    Quando US: traduz query para inglês para retornar vídeos dos EUA (ex: Investimento -> Investment).
    outliers_only=True: só vídeos com views >= 10x inscritos. sort_by=outlier: ordena por outlier_ratio.
    recent_scan=True: varredura sem palavra-chave (uploads recentes).
    """
    from app.pro.application.use_cases.search_videos_live import SearchVideosLiveUseCase
    from app.api.llm import translate_text_for_user
    from app.utils.hybrid_discovery_order import get_ordered_enabled_discovery_sources

    q_clean = (q or "").strip()
    if not recent_scan and not q_clean:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Informe o termo de busca (q) ou use recent_scan=true.",
        )

    if not get_ordered_enabled_discovery_sources(db, current_user):
        raise HTTPException(
            status_code=503,
            detail=(
                "Nenhuma fonte ativa para descoberta em Configuração > Dados Híbridos. "
                "Ative YouTube Data API, yt-dlp ou Playwright e defina a ordem de prioridade."
            ),
        )

    if global_mode:
        effective_country = "US"
    else:
        cc = (country or "BR").strip().upper()[:2]
        effective_country = cc if len(cc) == 2 and cc.isalpha() else "BR"
    effective_query = q_clean

    if effective_country == "US" and effective_query and not continuation and not recent_scan:
        effective_query = translate_text_for_user(db, str(current_user.id), effective_query, "en-US")

    use_case = SearchVideosLiveUseCase(db)
    result = use_case.execute(
        query=effective_query,
        country=effective_country,
        limit=min(limit, 50),
        continuation=continuation,
        search_type=search_type,
        min_views=min_views,
        max_views=max_views,
        date_range=date_range,
        sort_by=sort_by,
        channel_size=channel_size,
        launch_id=launch_id,
        user_id=str(current_user.id),
        outliers_only=outliers_only,
        recent_scan=recent_scan,
        exclude_music=exclude_music,
        subscribers_min=subscribers_min,
        subscribers_max=subscribers_max,
        multiplier_min=multiplier_min,
        multiplier_max=multiplier_max,
    )
    if settings.discovery_cache_track_search_popularity and effective_query and not recent_scan:
        from app.repositories.discovery_query_popularity_repository import (
            DiscoveryQueryPopularityRepository,
        )

        DiscoveryQueryPopularityRepository(db).record_use(effective_query)
    return result


@router.get("/trending-seeds", response_model=TrendingSeedsResponse)
def get_trending_seeds(
    current_user: User = Depends(get_current_user),
):
    """
    Tendências reais por região: Brasil e Global (US).
    Fonte: YouTube Autocomplete (mesma do Alphabet Soup). Nada mocado.
    Cache ~2h. Retorna termos mais buscados no YouTube em cada região.
    """
    from app.services.keyword_service import get_trending_seeds_by_region

    data = get_trending_seeds_by_region(countries=["BR", "US"], max_per_country=12)
    return TrendingSeedsResponse(
        brasil=data.get("BR", []),
        global_=data.get("US", []),
    )


@router.get("/suggest-keywords", response_model=SuggestKeywordsResponse)
def suggest_keywords(
    q: str,
    country: str = "BR",
    max_suggestions: int = 30,
    expand: bool = False,
    launch_id: str | None = None,
    global_mode: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Motor A: Sugestões de keywords via YouTube Autocomplete Alphabet Soup.
    global_mode=True: traduz a seed para EN e busca em US (EUA/UK), CPM em dólar.
    Se launch_id for informado e o lançamento for GLOBAL, mesmo comportamento.
    """
    from app.services.keyword_service import expand_keyword_alphabet_soup
    from app.repositories.niche_repository import UserLaunchRepository
    from app.repositories.cpm_repository import CPMRepository
    from app.services.cpm_estimate_service import get_estimated_cpm_label
    from app.api.llm import translate_seed_to_viral_us
    from fastapi import HTTPException

    seed = (q or "").strip()
    if not seed:
        return SuggestKeywordsResponse(keywords=[])

    effective_country = country or "BR"
    effective_seed = seed
    if global_mode:
        effective_country = "US"
        # Tradução de intenção: termo viral EUA (curiosidade/mistério), não literal
        effective_seed = translate_seed_to_viral_us(db, str(current_user.id), seed)
    elif launch_id:
        launch_repo = UserLaunchRepository(db)
        launch = launch_repo.get_by_id(launch_id, str(current_user.id))
        if launch and (getattr(launch, "target_market", "") or "BR").upper() == "GLOBAL":
            effective_country = "US"
            effective_seed = translate_seed_to_viral_us(db, str(current_user.id), seed)

    try:
        raw = expand_keyword_alphabet_soup(
            effective_seed,
            max_suggestions=min(max_suggestions, 100),
            country=effective_country,
            expand=expand,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao buscar sugestões: {e}")

    # CPM estimado: tabela cpm_configs (niche+país). Inferência de nicho pelo texto da keyword.
    cpm_repo = CPMRepository(db)
    keywords = []
    for r in raw:
        item = dict(r)
        if "estimated_cpm_usd" not in item:
            kw_text = item.get("keyword") or ""
            item["estimated_cpm_usd"] = get_estimated_cpm_label(kw_text, effective_country, cpm_repo)
        keywords.append(KeywordSuggestionItem(**item))
    return SuggestKeywordsResponse(keywords=keywords)


@router.get("/summary", response_model=DashboardSummary)
def get_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Resumo do dashboard: total de vídeos, média VPH, total de outliers e canais.
    Baseado nos canais que o usuário rastreia.
    """
    from app.pro.application.use_cases import GetDashboardSummaryUseCase
    use_case = GetDashboardSummaryUseCase(db)
    return use_case.execute(current_user.id)


@router.post("/refresh", response_model=DashboardRefreshResponse, status_code=status.HTTP_200_OK)
def refresh_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Executa scraper + analyzer manualmente para os canais do usuário.
    Atualiza vídeos, métricas, VPH e outliers sem aguardar o job agendado.
    Usa a API key do YouTube da Configuração de Dados Híbridos do usuário, se configurada.
    """
    from app.pro.application.use_cases import RunDashboardRefreshUseCase
    youtube_api_key = get_user_youtube_api_key(db, current_user)
    use_case = RunDashboardRefreshUseCase(db)
    return use_case.execute(current_user.id, youtube_api_key=youtube_api_key)


@router.get("/outliers", response_model=list[OutlierVideoItem])
def get_outliers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    channel_id: str | None = None,
    min_vph: float | None = None,
    max_vph: float | None = None,
    is_short: bool | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    sort_by: str = "last_vph",
    sort_order: str = "desc",
    limit: int = 100,
):
    """
    Lista vídeos outliers (VPH acima da média do canal) dos canais que o usuário rastreia.

    Filtros disponíveis:
    - channel_id: Filtrar por canal específico
    - min_vph/max_vph: Faixa de VPH
    - is_short: True para Shorts, False para vídeos longos
    - date_from/date_to: Período de publicação (formato: YYYY-MM-DD)
    - search: Busca por texto no título
    - sort_by: Ordenar por (last_vph, total_views, published_at)
    - sort_order: asc ou desc
    - limit: Limite de resultados (max 500)
    """
    from app.pro.application.use_cases import GetOutliersUseCase
    use_case = GetOutliersUseCase(db)
    return use_case.execute(
        current_user.id,
        channel_id=channel_id,
        min_vph=min_vph,
        max_vph=max_vph,
        is_short=is_short,
        date_from=date_from,
        date_to=date_to,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
    )


@router.get("/outliers/titles", response_model=list[OutlierTitleItem])
def get_outlier_titles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    channel_id: str | None = None,
    min_vph: float | None = None,
    max_vph: float | None = None,
    is_short: bool | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    sort_by: str = "last_vph",
    sort_order: str = "desc",
    limit: int = 100,
):
    """
    Banco de Títulos Outliers - lista títulos de vídeos que viralizaram.
    Útil para inspirar novos títulos baseados em padrões de sucesso.

    Filtros disponíveis:
    - channel_id: Filtrar por canal específico
    - min_vph/max_vph: Faixa de VPH
    - is_short: True para Shorts, False para vídeos longos
    - date_from/date_to: Período de publicação (formato: YYYY-MM-DD)
    - search: Busca por texto no título
    - sort_by: Ordenar por (last_vph, total_views, published_at)
    - sort_order: asc ou desc
    - limit: Limite de resultados (max 500)
    """
    from app.pro.application.use_cases import GetOutlierTitlesUseCase
    use_case = GetOutlierTitlesUseCase(db)
    return use_case.execute(
        current_user.id,
        channel_id=channel_id,
        min_vph=min_vph,
        max_vph=max_vph,
        is_short=is_short,
        date_from=date_from,
        date_to=date_to,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
    )


@router.get("/stats/video-types", response_model=dict)
def get_video_type_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Estatísticas de vídeos por tipo (Shorts vs Longs) dos canais do usuário.
    """
    from app.pro.application.use_cases import GetVideoTypeStatsUseCase
    use_case = GetVideoTypeStatsUseCase(db)
    return use_case.execute(current_user.id)


@router.get("/insights", response_model=dict)
def get_insights(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Painel de Insights Estratégicos - métricas consolidadas para análise.
    Retorna métricas avançadas de performance dos canais rastreados.
    """
    from app.pro.application.use_cases import GetInsightsUseCase
    use_case = GetInsightsUseCase(db)
    return use_case.execute(current_user.id)


@router.get("/outliers/export/csv")
def export_outliers_csv(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    channel_id: str | None = None,
    min_vph: float | None = None,
    max_vph: float | None = None,
    is_short: bool | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    sort_by: str = "last_vph",
    sort_order: str = "desc",
    limit: int = 1000,
):
    """
    Exporta outliers filtrados para CSV.
    Útil para análise em Excel ou outras ferramentas.

    Filtros disponíveis (mesmos do endpoint /outliers):
    - channel_id, min_vph, max_vph, is_short, date_from, date_to, search
    - sort_by: last_vph, total_views, published_at
    - sort_order: asc, desc
    - limit: máximo 2000 registros
    """
    from app.pro.application.use_cases import ExportOutliersCsvUseCase
    use_case = ExportOutliersCsvUseCase(db)
    content, filename = use_case.execute(
        current_user.id,
        channel_id=channel_id,
        min_vph=min_vph,
        max_vph=max_vph,
        is_short=is_short,
        date_from=date_from,
        date_to=date_to,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/timeline")
def get_timeline(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna dados de timeline para gráficos do dashboard."""
    try:
        from app.pro.application.use_cases import GetTimelineUseCase
        use_case = GetTimelineUseCase(db)
        return use_case.execute(current_user.id, days=days)
    except Exception as e:
        return {"data": [], "error": str(e)}


@router.get("/channel-comparison")
def get_channel_comparison(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna dados para comparação entre canais do usuário."""
    try:
        from app.pro.application.use_cases import GetChannelComparisonUseCase
        use_case = GetChannelComparisonUseCase(db)
        return use_case.execute(current_user.id)
    except Exception as e:
        return {"data": [], "error": str(e)}


@router.get("/outliers/titles/export/csv")
def export_outlier_titles_csv(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    channel_id: str | None = None,
    min_vph: float | None = None,
    max_vph: float | None = None,
    is_short: bool | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    sort_by: str = "last_vph",
    sort_order: str = "desc",
    limit: int = 1000,
):
    """
    Exporta títulos de outliers para CSV.
    Útil para análise de padrões de títulos que viralizaram.

    Filtros disponíveis (mesmos do endpoint /outliers/titles):
    - channel_id, min_vph, max_vph, is_short, date_from, date_to, search
    - sort_by: last_vph, total_views, published_at
    - sort_order: asc, desc
    - limit: máximo 2000 registros
    """
    from app.pro.application.use_cases import ExportOutlierTitlesCsvUseCase
    use_case = ExportOutlierTitlesCsvUseCase(db)
    content, filename = use_case.execute(
        current_user.id,
        channel_id=channel_id,
        min_vph=min_vph,
        max_vph=max_vph,
        is_short=is_short,
        date_from=date_from,
        date_to=date_to,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
