from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.channel import ChannelCreate, ChannelResponse
from app.services.channel_service import ChannelService
from app.core.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/channels", tags=["channels"])


@router.post("", response_model=ChannelResponse, status_code=status.HTTP_201_CREATED)
def add_channel(
    data: ChannelCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Adiciona um canal do YouTube para rastreamento (por ID)."""
    service = ChannelService(db)
    channel = service.add_channel(current_user.id, data)
    return ChannelResponse(
        id=channel.id,
        user_id=str(channel.user_id),
        title=channel.title,
        thumbnail_url=channel.thumbnail_url,
        custom_url=channel.custom_url,
        sub_count=channel.sub_count,
        avg_views_baseline=channel.avg_views_baseline,
        last_updated=channel.last_updated,
    )


@router.get("", response_model=list[ChannelResponse])
def list_my_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista os canais que o usuário está rastreando."""
    service = ChannelService(db)
    channels = service.list_my_channels(current_user.id)
    return [
        ChannelResponse(
            id=c.id,
            user_id=str(c.user_id),
            title=c.title,
            thumbnail_url=c.thumbnail_url,
            custom_url=c.custom_url,
            sub_count=c.sub_count,
            avg_views_baseline=c.avg_views_baseline,
            last_updated=c.last_updated,
        )
        for c in channels
    ]


@router.delete("/{channel_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove um canal do seu rastreamento."""
    service = ChannelService(db)
    service.remove_channel(channel_id, current_user.id)
