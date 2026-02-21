"""Use case: lista vídeos outliers dos canais do usuário."""
from uuid import UUID
from typing import Optional

from sqlalchemy.orm import Session

from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.schemas.dashboard import OutlierVideoItem


class GetOutliersUseCase:
    def __init__(self, db: Session):
        self._channel_repo = ChannelRepository(db)
        self._video_repo = VideoRepository(db)

    def execute(
        self,
        user_id: UUID,
        channel_id: Optional[str] = None,
        min_vph: Optional[float] = None,
        max_vph: Optional[float] = None,
        is_short: Optional[bool] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: str = "last_vph",
        sort_order: str = "desc",
        limit: int = 100,
    ) -> list[OutlierVideoItem]:
        channel_tuples = self._channel_repo.list_by_user_id(user_id)
        channel_ids = [c.id for c, _ in channel_tuples]
        channel_by_id = {c.id: c for c, _ in channel_tuples}

        if channel_id and channel_id not in channel_ids:
            return []
        target_channel_ids = [channel_id] if channel_id else channel_ids

        videos = self._video_repo.list_filtered(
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
            limit=min(limit, 500),
        )

        return [
            OutlierVideoItem(
                id=v.id,
                title=v.title,
                channel_id=v.channel_id,
                channel_title=(
                    channel_by_id[v.channel_id].title if v.channel_id in channel_by_id else None
                ),
                last_vph=v.last_vph,
                total_views=v.total_views,
                thumbnail_url=v.thumbnail_url,
                published_at=v.published_at,
            )
            for v in videos
        ]
