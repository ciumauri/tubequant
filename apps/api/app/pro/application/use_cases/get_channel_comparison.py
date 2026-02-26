"""Use case: comparação entre canais do usuário."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.repositories.channel_repository import ChannelRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository


class GetChannelComparisonUseCase:
    def __init__(self, db: Session):
        self._channel_repo = ChannelRepository(db)
        self._snapshot_repo = ChannelSnapshotRepository(db)

    def execute(self, user_id: UUID) -> dict:
        channel_tuples = self._channel_repo.list_by_user_id(user_id)

        comparison_data = []
        for channel, category in channel_tuples:
            recent_snapshots = self._snapshot_repo.get_recent_snapshots(channel.id, days=7)
            growth_7d = 0.0
            if len(recent_snapshots) >= 2:
                oldest = recent_snapshots[0]
                newest = recent_snapshots[-1]
                if oldest.sub_count and newest.sub_count:
                    growth_7d = ((newest.sub_count - oldest.sub_count) / oldest.sub_count) * 100

            comparison_data.append({
                "id": channel.id,
                "title": channel.title,
                "thumbnail_url": channel.thumbnail_url,
                "subscribers": channel.sub_count or 0,
                "views": channel.view_count or 0,
                "videos": channel.video_count or 0,
                "category": category,
                "growth_7d": round(growth_7d, 2),
                "last_updated": (
                    channel.last_updated.isoformat() if channel.last_updated else None
                ),
            })

        comparison_data.sort(key=lambda x: x["subscribers"], reverse=True)
        return {"data": comparison_data}
