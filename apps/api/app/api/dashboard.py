"""Endpoints do dashboard: resumo, outliers, refresh manual e exportação."""

import csv
import io
from datetime import datetime
from fastapi import APIRouter, Depends, status, Response

from app.api.dependencies import get_current_user
from app.models.user import User
from app.models.channel import Channel
from app.models.video import Video
from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository
from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
from app.schemas.dashboard import (
    DashboardSummary,
    OutlierVideoItem,
    DashboardRefreshResponse,
    OutlierTitleItem,
    ScrapedVideoItem,
    ScrapedVideosFilters,
    ScrapedNicheItem,
    ScrapedSubnicheItem,
)
from app.services.jobs_service import JobsService
from app.core.database import get_db
from sqlalchemy.orm import Session
from sqlalchemy import select, func

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _scraped_video_thumbnail_url(row) -> str | None:
    """URL da thumbnail: do banco ou fallback YouTube por video_id."""
    if getattr(row, "thumbnail_url", None):
        return row.thumbnail_url.strip() or None
    vid = getattr(row, "video_id", None)
    if vid:
        return f"https://img.youtube.com/vi/{vid}/mqdefault.jpg"
    return None


@router.get("/scraped-videos", response_model=list[ScrapedVideoItem])
def get_scraped_videos(
    limit: int = 80,
    niche: str | None = None,
    subniche: str | None = None,
    country: str | None = None,
    search: str | None = None,
    sort: str = "recent",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Vídeos raspados do YouTube. Filtros: country, niche, subniche, search (título/canal).
    sort: recent (mais recentes) | title (título A-Z).
    """
    repo = ScrapedYouTubeRepository(db)
    rows = repo.list_recent(
        limit=limit,
        niche=niche,
        subniche=subniche,
        country=country,
        search=search,
        sort=sort if sort in ("recent", "title") else "recent",
    )
    return [
        ScrapedVideoItem(
            video_id=r.video_id,
            title=r.title,
            view_count_text=r.view_count_text,
            channel_title=r.channel_title,
            thumbnail_url=_scraped_video_thumbnail_url(r),
            source=r.source or "",
            country=r.country,
            scraped_at=r.scraped_at,
        )
        for r in rows
    ]


@router.get("/scraped-videos/filters", response_model=ScrapedVideosFilters)
def get_scraped_videos_filters(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista países e nichos/sources disponíveis para filtrar vídeos raspados."""
    repo = ScrapedYouTubeRepository(db)
    return ScrapedVideosFilters(
        countries=repo.list_distinct_countries(),
        sources=repo.list_distinct_sources(),
    )


@router.get("/scraped-videos/niches", response_model=list[ScrapedNicheItem])
def get_scraped_niches(
    # current_user: User = Depends(get_current_user),  # Removido temporariamente para testes
    db: Session = Depends(get_db),
):
    """Apenas nichos principais extraídos do scraper (sem "›")."""
    repo = ScrapedYouTubeRepository(db)
    rows = repo.list_sources_with_counts()
    
    niches = []
    for source, count in rows:
        if "›" not in source:
            # É nicho principal
            niches.append(ScrapedNicheItem(
                source=source,
                video_count=count,
                is_subniche=False
            ))
    
    return niches


@router.get("/scraped-videos/subniches", response_model=list[ScrapedSubnicheItem])
def get_scraped_subniches(
    # current_user: User = Depends(get_current_user),  # Removido temporariamente para testes
    db: Session = Depends(get_db),
):
    """Apenas subnichos extraídos do scraper (com "›")."""
    repo = ScrapedYouTubeRepository(db)
    rows = repo.list_sources_with_counts()
    
    subniches = []
    for source, count in rows:
        if "›" in source:
            # É subnicho - extrair nicho pai
            parts = source.split(" › ")
            parent_niche = parts[0] if parts else source
            subniches.append(ScrapedSubnicheItem(
                source=source,
                parent_niche=parent_niche,
                video_count=count
            ))
    
    return subniches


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
    service = JobsService(db)
    return service.run_refresh_for_user(current_user.id)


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
    channel_repo = ChannelRepository(db)
    video_repo = VideoRepository(db)

    channel_tuples = channel_repo.list_by_user_id(current_user.id)
    channel_ids = [c.id for c, _ in channel_tuples]
    channel_by_id = {c.id: c for c, _ in channel_tuples}

    # Se channel_id foi fornecido, valida se pertence ao usuário
    if channel_id and channel_id not in channel_ids:
        # Retorna CSV vazio
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            ["id", "title", "channel_title", "last_vph", "total_views", "published_at", "is_short"]
        )
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=outliers_empty.csv"},
        )

    # Se tiver channel_id específico, usa apenas ele
    target_channel_ids = [channel_id] if channel_id else channel_ids

    # Busca outliers
    videos = video_repo.list_filtered(
        target_channel_ids,
        outliers_only=True,
        min_vph=min_vph,
        max_vph=max_vph,
        is_short=is_short,
        date_from=date_from,
        date_to=date_to,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=min(limit, 2000),
    )

    # Gera CSV
    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow(
        [
            "Video ID",
            "Título",
            "Canal",
            "Channel ID",
            "VPH",
            "Total Views",
            "Data Publicação",
            "Tipo",
            "URL",
        ]
    )

    # Dados
    for v in videos:
        channel_title = channel_by_id[v.channel_id].title if v.channel_id in channel_by_id else None
        video_type = "Short" if v.is_short else "Long"
        youtube_url = f"https://youtube.com/watch?v={v.id}"

        writer.writerow(
            [
                v.id,
                v.title or "",
                channel_title or "",
                v.channel_id,
                v.last_vph or 0,
                v.total_views or 0,
                v.published_at.strftime("%Y-%m-%d %H:%M") if v.published_at else "",
                video_type,
                youtube_url,
            ]
        )

    # Gera nome do arquivo com timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"outliers_{timestamp}.csv"

    return Response(
        content=output.getvalue(),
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
    channel_repo = ChannelRepository(db)
    video_repo = VideoRepository(db)

    channel_tuples = channel_repo.list_by_user_id(current_user.id)
    channel_ids = [c.id for c, _ in channel_tuples]
    channel_by_id = {c.id: c for c, _ in channel_tuples}

    # Se channel_id foi fornecido, valida se pertence ao usuário
    if channel_id and channel_id not in channel_ids:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Video ID", "Título", "Canal", "VPH", "Views", "Data", "Tipo"])
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=titulos_outliers_empty.csv"},
        )

    target_channel_ids = [channel_id] if channel_id else channel_ids

    # Busca outliers com títulos válidos
    videos = video_repo.list_filtered(
        target_channel_ids,
        outliers_only=True,
        min_vph=min_vph if min_vph else 1000,
        max_vph=max_vph,
        is_short=is_short,
        date_from=date_from,
        date_to=date_to,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=min(limit, 2000),
    )

    # Filtra apenas vídeos com títulos
    titled_videos = [v for v in videos if v.title and len(v.title.strip()) > 5]

    # Gera CSV
    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow(
        [
            "Video ID",
            "Título",
            "Canal",
            "Channel ID",
            "VPH",
            "Total Views",
            "Data Publicação",
            "Tipo",
            "URL",
        ]
    )

    # Dados
    for v in titled_videos:
        channel_title = channel_by_id[v.channel_id].title if v.channel_id in channel_by_id else None
        video_type = "Short" if v.is_short else "Long"
        youtube_url = f"https://youtube.com/watch?v={v.id}"

        writer.writerow(
            [
                v.id,
                v.title or "",
                channel_title or "",
                v.channel_id,
                v.last_vph or 0,
                v.total_views or 0,
                v.published_at.strftime("%Y-%m-%d %H:%M") if v.published_at else "",
                video_type,
                youtube_url,
            ]
        )

    # Gera nome do arquivo com timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"titulos_outliers_{timestamp}.csv"

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
