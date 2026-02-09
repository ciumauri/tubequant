from fastapi import APIRouter, Depends, HTTPException, Header, Query, status

from app.api.dependencies import get_current_user
from app.models.channel import Channel
from app.models.user import User
from app.schemas.channel import ChannelCreate, ChannelResponse, ChannelUpdate
from app.services.channel_service import ChannelService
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
    earnings = estimate_earnings(channel.view_count)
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
