"""Endpoints do dashboard: resumo, outliers e refresh manual."""
from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_current_user
from app.models.user import User
from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.schemas.dashboard import DashboardSummary, OutlierVideoItem, DashboardRefreshResponse
from app.services.jobs_service import JobsService
from app.core.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def get_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Resumo do dashboard: total de vídeos, média VPH, total de outliers e canais.
    Baseado nos canais que o usuário rastreia.
    """
    channel_repo = ChannelRepository(db)
    video_repo = VideoRepository(db)

    channel_tuples = channel_repo.list_by_user_id(current_user.id)
    channel_ids = [c.id for c, _ in channel_tuples]

    total_videos = video_repo.count_by_channel_ids(channel_ids)
    total_outliers = video_repo.count_outliers_by_channel_ids(channel_ids)
    avg_vph = video_repo.avg_vph_by_channel_ids(channel_ids)

    return DashboardSummary(
        total_videos=total_videos,
        avg_vph=round(avg_vph, 2) if avg_vph is not None else None,
        total_outliers=total_outliers,
        total_channels=len(channel_tuples),
    )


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
):
    """
    Lista vídeos outliers (VPH acima da média do canal) dos canais que o usuário rastreia.
    """
    channel_repo = ChannelRepository(db)
    video_repo = VideoRepository(db)

    channel_tuples = channel_repo.list_by_user_id(current_user.id)
    channel_ids = [c.id for c, _ in channel_tuples]
    channel_by_id = {c.id: c for c, _ in channel_tuples}

    videos = video_repo.list_by_channel_ids(channel_ids, outliers_only=True)

    return [
        OutlierVideoItem(
            id=v.id,
            title=v.title,
            channel_id=v.channel_id,
            channel_title=(channel_by_id[v.channel_id].title if v.channel_id in channel_by_id else None),
            last_vph=v.last_vph,
            total_views=v.total_views,
            thumbnail_url=v.thumbnail_url,
            published_at=v.published_at,
        )
        for v in videos
    ]
