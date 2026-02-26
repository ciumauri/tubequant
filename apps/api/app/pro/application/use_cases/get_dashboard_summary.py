"""Use case: resumo do dashboard (total vídeos, média VPH, outliers, canais)."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.schemas.dashboard import DashboardSummary


class GetDashboardSummaryUseCase:
    def __init__(self, db: Session):
        self._channel_repo = ChannelRepository(db)
        self._video_repo = VideoRepository(db)

    def execute(self, user_id: UUID) -> DashboardSummary:
        channel_tuples = self._channel_repo.list_by_user_id(user_id)
        channel_ids = [c.id for c, _ in channel_tuples]

        total_videos = self._video_repo.count_by_channel_ids(channel_ids)
        total_outliers = self._video_repo.count_outliers_by_channel_ids(channel_ids)
        avg_vph = self._video_repo.avg_vph_by_channel_ids(channel_ids)

        return DashboardSummary(
            total_videos=total_videos,
            avg_vph=round(avg_vph, 2) if avg_vph is not None else None,
            total_outliers=total_outliers,
            total_channels=len(channel_tuples),
        )
