"""Use case: estatísticas de vídeos por tipo (Shorts vs Longs)."""
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.video import Video
from app.repositories.channel_repository import ChannelRepository


class GetVideoTypeStatsUseCase:
    def __init__(self, db: Session):
        self._db = db
        self._channel_repo = ChannelRepository(db)

    def execute(self, user_id: UUID) -> dict:
        channel_tuples = self._channel_repo.list_by_user_id(user_id)
        channel_ids = [c.id for c, _ in channel_tuples]

        if not channel_ids:
            return {"shorts_count": 0, "longs_count": 0, "shorts_percentage": 0}

        from sqlalchemy import func
        shorts_stmt = (
            select(func.count())
            .select_from(Video)
            .where(Video.channel_id.in_(channel_ids))
            .where(Video.is_short == True)
        )
        longs_stmt = (
            select(func.count())
            .select_from(Video)
            .where(Video.channel_id.in_(channel_ids))
            .where(Video.is_short == False)
        )
        shorts_count = self._db.scalar(shorts_stmt) or 0
        longs_count = self._db.scalar(longs_stmt) or 0
        total = shorts_count + longs_count

        return {
            "shorts_count": shorts_count,
            "longs_count": longs_count,
            "shorts_percentage": round((shorts_count / total) * 100, 1) if total > 0 else 0,
        }
