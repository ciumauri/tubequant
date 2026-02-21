"""Use case: dados de timeline (evolução de inscritos/views por data)."""
from datetime import datetime, timedelta
from uuid import UUID
from sqlalchemy.orm import Session

from app.repositories.channel_repository import ChannelRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository


class GetTimelineUseCase:
    def __init__(self, db: Session):
        self._channel_repo = ChannelRepository(db)
        self._snapshot_repo = ChannelSnapshotRepository(db)

    def execute(self, user_id: UUID, days: int = 30) -> dict:
        channel_tuples = self._channel_repo.list_by_user_id(user_id)
        channel_ids = [c.id for c, _ in channel_tuples]

        if not channel_ids:
            return {"data": [], "message": "Nenhum canal encontrado"}

        cutoff_date = datetime.utcnow() - timedelta(days=days)
        snapshots = self._snapshot_repo.get_timeline_data(channel_ids, cutoff_date)

        timeline_data = {}
        for snapshot in snapshots:
            date_key = snapshot.snapshot_date.strftime("%Y-%m-%d")
            if date_key not in timeline_data:
                timeline_data[date_key] = {
                    "date": date_key,
                    "total_subscribers": 0,
                    "total_views": 0,
                    "channel_count": 0,
                }
            timeline_data[date_key]["total_subscribers"] += snapshot.sub_count or 0
            timeline_data[date_key]["total_views"] += snapshot.view_count or 0
            timeline_data[date_key]["channel_count"] += 1

        result = sorted(timeline_data.values(), key=lambda x: x["date"])
        return {"data": result}
