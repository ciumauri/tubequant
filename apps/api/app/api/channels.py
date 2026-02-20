from fastapi import APIRouter, Depends, HTTPException, Header, Query, status
from typing import Optional

from app.api.dependencies import get_current_user
from app.models.channel import Channel
from app.models.user import User
from app.schemas.channel import ChannelCreate, ChannelResponse, ChannelUpdate
from app.schemas.ranking import ChannelGradeResponse, RankingListResponse, ChannelComparisonResponse
from app.services.channel_service import ChannelService
from app.services.ranking_service import RankingService
from app.services.earnings_estimator import estimate_earnings
from app.services.youtube_analytics_service import get_channel_analytics_summary
from app.core.database import get_db
from app.core.config import settings
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/channels", tags=["channels"])


def _channel_to_response(
    service: ChannelService,
    channel: Channel,
    user_id: str,
    category: str | None = None,
) -> ChannelResponse:
    """Monta ChannelResponse com crescimento 7d e estimativa de ganhos."""
    views_7d: int | None = None
    subs_7d: int | None = None
    growth = service.get_growth_7d(channel.id)
    if growth:
        views_7d, subs_7d = growth
    # Estimativa mensal: preferir views dos últimos 7d extrapoladas; senão média conservadora (total/60 meses)
    if views_7d is not None and views_7d > 0:
        monthly_views = int(views_7d * 30 / 7)
        earnings = estimate_earnings(1, monthly_views=monthly_views, category=category)
    else:
        earnings = estimate_earnings(channel.view_count, category=category)
    min_usd = earnings[0] if earnings else None
    max_usd = earnings[1] if earnings else None
    return ChannelResponse(
        id=channel.id,
        user_id=user_id,
        title=channel.title,
        thumbnail_url=channel.thumbnail_url,
        custom_url=channel.custom_url,
        sub_count=channel.sub_count,
        view_count=channel.view_count,
        video_count=channel.video_count,
        avg_views_baseline=channel.avg_views_baseline,
        category=category,
        last_updated=channel.last_updated,
        views_gained_7d=views_7d,
        subscribers_gained_7d=subs_7d,
        estimated_earnings_min_usd=min_usd,
        estimated_earnings_max_usd=max_usd,
    )


@router.post("", response_model=ChannelResponse, status_code=status.HTTP_201_CREATED)
def add_channel(
    data: ChannelCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Adiciona um canal do YouTube para rastreamento (por ID)."""
    service = ChannelService(db)
    channel, category = service.add_channel(current_user.id, data)
    return _channel_to_response(service, channel, str(current_user.id), category)


@router.get("", response_model=list[ChannelResponse])
def list_my_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista os canais que o usuário está rastreando (com crescimento 7d e estimativa de ganhos)."""
    service = ChannelService(db)
    user_id_str = str(current_user.id)
    items = service.list_my_channels(current_user.id)
    return [_channel_to_response(service, ch, user_id_str, cat) for ch, cat in items]


@router.patch("/{channel_id}", response_model=ChannelResponse)
def update_channel(
    channel_id: str,
    data: ChannelUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atualiza metadados do canal (ex: categoria/nicho)."""
    service = ChannelService(db)
    channel, category = service.update_channel(channel_id, current_user.id, data)
    return _channel_to_response(service, channel, str(current_user.id), category)


@router.patch("/{channel_id}/refresh", response_model=ChannelResponse)
def refresh_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atualiza metadados do canal (título, thumbnail, inscritos) pela YouTube API e snapshot do dia."""
    service = ChannelService(db)
    channel, category = service.refresh_channel_metadata(channel_id, current_user.id)
    return _channel_to_response(service, channel, str(current_user.id), category)


@router.post("/jobs/update-snapshots", status_code=status.HTTP_200_OK)
def update_all_snapshots_job(
    x_jobs_token: str = Header(..., alias="X-Jobs-Token"),
    db: Session = Depends(get_db),
):
    """
    Endpoint para job agendado atualizar snapshots de todos os canais.
    Protegido por token (configure JOBS_TOKEN no .env).
    Pode ser chamado via cron: curl -H "X-Jobs-Token: <token>" http://api:8000/api/channels/jobs/update-snapshots
    """
    if not settings.jobs_token or settings.jobs_token != x_jobs_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
        )
    service = ChannelService(db)
    result = service.update_all_snapshots()
    return result


@router.delete("/{channel_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove um canal do seu rastreamento."""
    service = ChannelService(db)
    service.remove_channel(channel_id, current_user.id)


@router.get("/deleted/list", response_model=list[ChannelResponse])
def list_deleted_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista canais excluídos/deletados que o usuário rastreava.
    Útil para identificar canais que sumiram do YouTube.
    """
    service = ChannelService(db)
    channels = service.list_deleted_channels(current_user.id)
    return [
        _channel_to_response(service, ch, str(current_user.id), cat)
        for ch, cat in channels
    ]


@router.get("/{channel_id}/growth-history", response_model=list[dict])
def get_channel_growth_history(
    channel_id: str,
    days: int = Query(30, ge=7, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Histórico de crescimento do canal (views e subs) nos últimos N dias.
    Default: 30 dias. Min: 7, Max: 365.
    """
    service = ChannelService(db)
    # Verifica se usuário rastreia este canal
    user_channels = service.list_by_user_id(current_user.id)
    if not any(ch.id == channel_id for ch, _ in user_channels):
        raise HTTPException(status_code=404, detail="Canal não encontrado")
    
    history = service.get_growth_history(channel_id, days)
    return history


@router.get("/rankings/growth", response_model=list[dict])
def get_growth_rankings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=5, le=50),
):
    """
    Rankings de canais com maior crescimento (views e subs ganhos em 7d).
    Retorna top N canais com maior crescimento.
    """
    service = ChannelService(db)
    return service.get_growth_rankings(current_user.id, limit)


@router.get("/{channel_id}/analyze", response_model=dict)
def analyze_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Análise detalhada de um canal.
    Retorna métricas básicas do canal + analytics (se disponível).
    """
    service = ChannelService(db)
    
    # Verificar se usuário rastreia este canal
    user_channels = service.list_by_user_id(current_user.id)
    channel = None
    for ch, _ in user_channels:
        if ch.id == channel_id:
            channel = ch
            break
    
    if not channel:
        raise HTTPException(status_code=404, detail="Canal não encontrado ou não rastreado")
    
    # Métricas básicas do canal
    growth = service.get_growth_7d(channel.id)
    views_7d, subs_7d = growth if growth else (None, None)
    earnings = estimate_earnings(channel.view_count)
    
    analysis = {
        "channel": {
            "id": channel.id,
            "title": channel.title,
            "thumbnail_url": channel.thumbnail_url,
            "sub_count": channel.sub_count,
            "view_count": channel.view_count,
            "video_count": channel.video_count,
            "avg_views_baseline": channel.avg_views_baseline,
            "last_updated": channel.last_updated,
            "views_gained_7d": views_7d,
            "subscribers_gained_7d": subs_7d,
            "estimated_earnings_min_usd": earnings[0] if earnings else None,
            "estimated_earnings_max_usd": earnings[1] if earnings else None,
        },
        "analytics": None,
        "message": None
    }
    
    # Tentar obter analytics do YouTube (só funciona para canais do próprio usuário)
    try:
        analytics = get_channel_analytics_summary(current_user, db, last_days=30)
        # Só incluir analytics se for do mesmo canal
        if analytics.get("channelId") == channel_id:
            analysis["analytics"] = analytics
            analysis["message"] = "Analytics detalhados disponíveis (seu próprio canal)"
        else:
            analysis["message"] = "Analytics detalhados disponíveis apenas para seu próprio canal do YouTube"
    except HTTPException as e:
        if "conecte sua conta Google" in str(e.detail):
            analysis["message"] = "Conecte sua conta Google para ver analytics detalhados"
        else:
            analysis["message"] = f"Analytics não disponíveis: {e.detail}"
    except Exception as e:
        analysis["message"] = f"Analytics não disponíveis: {str(e)}"
    
    return analysis


# ===== ENDPOINTS DE RANKING (SocialBlade-style) =====

@router.get("/ranking", response_model=RankingListResponse)
def get_channel_ranking(
    category: Optional[str] = Query(None, description="Filtrar por categoria"),
    country: Optional[str] = Query(None, description="Filtrar por país"),
    min_subscribers: Optional[int] = Query(None, description="Número mínimo de inscritos"),
    max_subscribers: Optional[int] = Query(None, description="Número máximo de inscritos"),
    sort_by: Optional[str] = Query("subscribers", description="Ordenar por: subscribers, views, growth, grade"),
    order: Optional[str] = Query("desc", description="Ordem: asc, desc"),
    limit: Optional[int] = Query(50, description="Limite de resultados"),
    offset: Optional[int] = Query(0, description="Offset para paginação"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca ranking de canais com filtros avançados."""
    try:
        # "Todas" ou vazio = sem filtro de categoria
        effective_category = None if category in (None, "", "Todas") else category
        ranking_service = RankingService(db)
        
        channels, total = ranking_service.get_channel_ranking(
            user_id=str(current_user.id),  # ADICIONADO user_id
            category=effective_category,
            country=country,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            sort_by=sort_by or "subscribers",
            order=order or "desc",
            limit=limit or 50,
            offset=offset or 0
        )
        
        has_more = (offset or 0) + len(channels) < total
        
        return RankingListResponse(
            channels=channels,
            total=total,
            has_more=has_more,
            filters_applied={
                "category": category,
                "country": country,
                "min_subscribers": min_subscribers,
                "max_subscribers": max_subscribers,
                "sort_by": sort_by,
                "order": order,
                "limit": limit,
                "offset": offset
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar ranking: {str(e)}"
        )


@router.get("/{channel_id}/grade", response_model=ChannelGradeResponse)
def get_channel_grade(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Calcula grade/nota do canal baseado em múltiplos fatores."""
    try:
        ranking_service = RankingService(db)
        channel_service = ChannelService(db)
        
        # Buscar canal
        channel = channel_service.get_channel(channel_id, current_user.id)
        if not channel:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Canal não encontrado"
            )
        
        # Buscar dados de crescimento
        growth_7d = None
        growth_30d = None
        growth_data = channel_service.get_growth_7d(channel_id)
        if growth_data:
            views_7d, subs_7d = growth_data
            # Converter para percentuais (simplificado)
            if channel.sub_count and channel.sub_count > 0:
                growth_7d = (subs_7d / channel.sub_count) * 100
                growth_30d = growth_7d * 4.3  # Estimativa para 30 dias
        
        # Calcular grade
        grade_data = ranking_service.calculate_channel_grade(
            channel, growth_7d, growth_30d
        )
        
        return ChannelGradeResponse(**grade_data)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao calcular grade: {str(e)}"
        )


@router.get("/{channel_id}/similar")
def get_similar_channels(
    channel_id: str,
    limit: Optional[int] = Query(10, description="Limite de canais similares"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca canais similares baseado em categoria e tamanho."""
    try:
        ranking_service = RankingService(db)
        channel_service = ChannelService(db)
        
        # Verificar se canal existe
        channel = channel_service.get_channel(channel_id, current_user.id)
        if not channel:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Canal não encontrado"
            )
        
        # Buscar canais similares
        similar_channels = ranking_service.get_similar_channels(channel_id, str(current_user.id), limit or 10)
        
        return similar_channels
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar canais similares: {str(e)}"
        )


@router.get("/compare")
def compare_channels(
    channel1: str = Query(..., description="ID do primeiro canal"),
    channel2: str = Query(..., description="ID do segundo canal"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compara dois canais lado a lado."""
    try:
        ranking_service = RankingService(db)
        channel_service = ChannelService(db)
        
        # Buscar ambos os canais
        ch1 = channel_service.get_channel(channel1, current_user.id)
        ch2 = channel_service.get_channel(channel2, current_user.id)
        
        if not ch1:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Canal {channel1} não encontrado"
            )
        
        if not ch2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Canal {channel2} não encontrado"
            )
        
        # Calcular grades
        grade1 = ranking_service.calculate_channel_grade(ch1)
        grade2 = ranking_service.calculate_channel_grade(ch2)
        
        # Montar resposta (ChannelRankingResponse exige str/number não nulos)
        def _safe_int(v):
            return int(v) if v is not None else 0

        response1 = {
            "channel_id": ch1.id,
            "title": ch1.title or "",
            "thumbnail_url": ch1.thumbnail_url or "",
            "sub_count": _safe_int(ch1.sub_count),
            "view_count": _safe_int(ch1.view_count),
            "video_count": _safe_int(ch1.video_count),
            "category": None,
            "grade": grade1["grade"],
            "global_rank": 0,
            "category_rank": None,
            "country_rank": None,
            "growth_7d": 0.0,
            "growth_30d": 0.0,
            "estimated_monthly_earnings": ranking_service._estimate_monthly_earnings(ch1.view_count, ch1.video_count),
            "created_at": ch1.last_updated.isoformat() if ch1.last_updated else "",
        }
        response2 = {
            "channel_id": ch2.id,
            "title": ch2.title or "",
            "thumbnail_url": ch2.thumbnail_url or "",
            "sub_count": _safe_int(ch2.sub_count),
            "view_count": _safe_int(ch2.view_count),
            "video_count": _safe_int(ch2.video_count),
            "category": None,
            "grade": grade2["grade"],
            "global_rank": 0,
            "category_rank": None,
            "country_rank": None,
            "growth_7d": 0.0,
            "growth_30d": 0.0,
            "estimated_monthly_earnings": ranking_service._estimate_monthly_earnings(ch2.view_count, ch2.video_count),
            "created_at": ch2.last_updated.isoformat() if ch2.last_updated else "",
        }
        comparison = {
            "winner_subscribers": channel1 if _safe_int(ch1.sub_count) > _safe_int(ch2.sub_count) else channel2,
            "winner_views": channel1 if _safe_int(ch1.view_count) > _safe_int(ch2.view_count) else channel2,
            "winner_growth": channel1 if grade1["score"] > grade2["score"] else channel2,
            "winner_grade": channel1 if grade1["score"] > grade2["score"] else channel2,
        }
        
        return ChannelComparisonResponse(
            channel1=response1,
            channel2=response2,
            comparison=comparison
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao comparar canais: {str(e)}"
        )
