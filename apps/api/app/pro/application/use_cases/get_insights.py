"""Use case: painel de insights estratégicos (métricas consolidadas)."""
from uuid import UUID
from sqlalchemy import func, select, desc
from sqlalchemy.orm import Session

from app.models.channel import Channel
from app.models.video import Video
from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository


class GetInsightsUseCase:
    def __init__(self, db: Session):
        self._db = db
        self._channel_repo = ChannelRepository(db)
        self._video_repo = VideoRepository(db)
        self._snapshot_repo = ChannelSnapshotRepository(db)

    def execute(self, user_id: UUID) -> dict:
        channel_tuples = self._channel_repo.list_by_user_id(user_id)
        channel_ids = [c.id for c, _ in channel_tuples]

        if not channel_ids:
            return {
                "total_channels": 0,
                "total_videos": 0,
                "total_outliers": 0,
                "avg_vph": 0,
                "top_performing_channel": None,
                "fastest_growing_channel": None,
                "content_distribution": {"shorts": 0, "longs": 0},
                "category_breakdown": [],
                "performance_trends": {"improving": 0, "stable": 0, "declining": 0},
            }

        total_videos = self._video_repo.count_by_channel_ids(channel_ids)
        total_outliers = self._video_repo.count_outliers_by_channel_ids(channel_ids)
        avg_vph = self._video_repo.avg_vph_by_channel_ids(channel_ids)

        top_channel_stmt = (
            select(Channel, func.avg(Video.last_vph).label("avg_channel_vph"))
            .join(Video, Video.channel_id == Channel.id)
            .where(Channel.id.in_(channel_ids))
            .where(Video.last_vph.isnot(None))
            .group_by(Channel.id)
            .order_by(desc("avg_channel_vph"))
            .limit(1)
        )
        top_result = self._db.execute(top_channel_stmt).first()
        top_channel = None
        if top_result:
            ch, avg_ch_vph = top_result
            top_channel = {
                "id": ch.id,
                "title": ch.title,
                "avg_vph": round(float(avg_ch_vph or 0), 2),
            }

        fastest_growing = None
        max_growth = -1
        for ch, _ in channel_tuples:
            growth = self._snapshot_repo.get_growth_7d(ch.id)
            if growth and growth[0] > max_growth:
                max_growth = growth[0]
                fastest_growing = {
                    "id": ch.id,
                    "title": ch.title,
                    "views_gained_7d": growth[0],
                    "subs_gained_7d": growth[1],
                }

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

        category_data = self._channel_repo.aggregate_by_category(user_id)

        improving, stable, declining = 0, 0, 0
        for ch, _ in channel_tuples:
            growth = self._snapshot_repo.get_growth_7d(ch.id)
            if growth:
                views_7d = growth[0]
                if views_7d > 10000:
                    improving += 1
                elif views_7d > 1000:
                    stable += 1
                else:
                    declining += 1

        return {
            "total_channels": len(channel_tuples),
            "total_videos": total_videos,
            "total_outliers": total_outliers,
            "avg_vph": round(avg_vph or 0, 2),
            "top_performing_channel": top_channel,
            "fastest_growing_channel": fastest_growing,
            "content_distribution": {
                "shorts": shorts_count,
                "longs": longs_count,
                "shorts_percentage": (
                    round((shorts_count / (shorts_count + longs_count)) * 100, 1)
                    if (shorts_count + longs_count) > 0
                    else 0
                ),
            },
            "category_breakdown": category_data,
            "performance_trends": {
                "improving": improving,
                "stable": stable,
                "declining": declining,
            },
        }
