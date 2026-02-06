from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_current_user
from app.models.channel import Channel
from app.models.user import User
from app.schemas.channel import ChannelCreate, ChannelResponse
from app.services.channel_service import ChannelService
from app.services.earnings_estimator import estimate_earnings
from app.services.youtube_analytics_service import get_channel_analytics_summary, get_my_youtube_channel_id, get_valid_google_token
from app.core.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/channels", tags=["channels"])


def _channel_to_response(service: ChannelService, channel: Channel) -> ChannelResponse:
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
        user_id=str(channel.user_id),
        title=channel.title,
        thumbnail_url=channel.thumbnail_url,
        custom_url=channel.custom_url,
        sub_count=channel.sub_count,
        view_count=channel.view_count,
        video_count=channel.video_count,
        avg_views_baseline=channel.avg_views_baseline,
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
    channel = service.add_channel(current_user.id, data)
    return _channel_to_response(service, channel)


@router.get("", response_model=list[ChannelResponse])
def list_my_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista os canais que o usuário está rastreando (com crescimento 7d e estimativa de ganhos)."""
    service = ChannelService(db)
    channels = service.list_my_channels(current_user.id)
    return [_channel_to_response(service, c) for c in channels]


@router.patch("/{channel_id}/refresh", response_model=ChannelResponse)
def refresh_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atualiza metadados do canal (título, thumbnail, inscritos) pela YouTube API e snapshot do dia."""
    service = ChannelService(db)
    channel = service.refresh_channel_metadata(channel_id, current_user.id)
    return _channel_to_response(service, channel)


@router.get("/analytics/me")
def get_my_channel_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    last_days: int = Query(30, ge=1, le=365),
):
    """
    Analytics do canal do usuário (YouTube Analytics API).
    Requer login com Google com escopos YouTube. Retorna views totais, views (7 dias),
    inscritos ganhos e série por dia para gráficos.
    """
    return get_channel_analytics_summary(current_user, db, last_days=last_days)


@router.get("/me/youtube-channel")
def get_my_youtube_channel(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna o channel ID do YouTube vinculado à conta Google do usuário (se houver)."""
    try:
        token = get_valid_google_token(current_user, db)
    except HTTPException:
        return {"channelId": None, "connected": False}
    channel_id = get_my_youtube_channel_id(token)
    return {"channelId": channel_id, "connected": channel_id is not None}


@router.delete("/{channel_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove um canal do seu rastreamento."""
    service = ChannelService(db)
    service.remove_channel(channel_id, current_user.id)
