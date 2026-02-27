"""Endpoints do dashboard: resumo, outliers, refresh manual e exportação."""

from fastapi import APIRouter, Depends, status, Response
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
)
from app.pro.application.use_cases import (
    GetScrapedVideosUseCase,
    GetScrapedVideosFiltersUseCase,
    GetScrapedNichesUseCase,
    GetScrapedSubnichesUseCase,
)
from app.core.database import get_db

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
    q: str,
    country: str | None = None,
    limit: int = 50,
    continuation: str | None = None,
    search_type: str | None = None,
    min_views: int | None = None,
    max_views: int | None = None,
    launch_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Busca vídeos no YouTube em tempo real (scraper). Filtros aplicados na busca:
    search_type: all|videos|shorts, min_views, max_views.
    Paginação: use continuation (next_token) para carregar mais.
    """
    from app.pro.application.use_cases.search_videos_live import SearchVideosLiveUseCase
    from app.utils.youtube_api import get_user_youtube_api_key
    from app.core.config import settings

    youtube_api_key = get_user_youtube_api_key(db, current_user) or settings.youtube_api_key or None

    use_case = SearchVideosLiveUseCase(db)
    return use_case.execute(
        query=q or "",
        country=country,
        limit=min(limit, 50),
        continuation=continuation,
        search_type=search_type,
        min_views=min_views,
        max_views=max_views,
        launch_id=launch_id,
        user_id=str(current_user.id),
        youtube_api_key=youtube_api_key,
    )


@router.get("/suggest-keywords", response_model=SuggestKeywordsResponse)
def suggest_keywords(
    q: str,
    country: str = "BR",
    max_suggestions: int = 20,
    current_user: User = Depends(get_current_user),
):
    """
    Motor A: Sugestões de keywords long-tail com volume de busca real via Google Ads Keyword Planner.
    API separada da busca de vídeos. Usuário pesquisa palavra → vê sugestões com volume e trend.
    """
    from app.services.keyword_service import expand_keyword_alphabet_soup
    from fastapi import HTTPException

    seed = (q or "").strip()
    if not seed:
        return SuggestKeywordsResponse(keywords=[])

    try:
        raw = expand_keyword_alphabet_soup(
            seed,
            max_suggestions=min(max_suggestions, 20),
            country=country,
        )
    except ValueError as e:
        # Credenciais não configuradas
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        err_str = str(e)
        if "PERMISSION_DENIED" in err_str or "AUTHORIZATION_ERROR" in err_str:
            raise HTTPException(
                status_code=403,
                detail="Credenciais Google Ads inválidas ou sem permissão. Verifique o developer token e OAuth.",
            )
        if "QUOTA_EXCEEDED" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            raise HTTPException(
                status_code=429,
                detail="Quota da Google Ads API atingida. Tente novamente mais tarde.",
            )
        raise HTTPException(status_code=500, detail=f"Erro ao consultar Google Ads API: {err_str}")

    keywords = [
        KeywordSuggestionItem(keyword=r["keyword"], volume_score=r["volume_score"], trend=r["trend"])
        for r in raw
    ]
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
    """
    from app.pro.application.use_cases import RunDashboardRefreshUseCase
    use_case = RunDashboardRefreshUseCase(db)
    return use_case.execute(current_user.id)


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
