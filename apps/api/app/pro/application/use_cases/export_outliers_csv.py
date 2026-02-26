"""Use case: exporta outliers filtrados para CSV."""
import csv
import io
from datetime import datetime
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository


class ExportOutliersCsvUseCase:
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
        limit: int = 2000,
    ) -> tuple[str, str]:
        """Returns (csv_content, filename)."""
        channel_tuples = self._channel_repo.list_by_user_id(user_id)
        channel_ids = [c.id for c, _ in channel_tuples]
        channel_by_id = {c.id: c for c, _ in channel_tuples}

        if channel_id and channel_id not in channel_ids:
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(
                ["id", "title", "channel_title", "last_vph", "total_views", "published_at", "is_short"]
            )
            return output.getvalue(), "outliers_empty.csv"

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
            limit=min(limit, 2000),
        )

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "Video ID",
                "Título",
                "Canal",
                "Channel ID",
                "VPH",
                "Total Views",
                "Data Publicação",
                "Tipo",
                "URL",
            ]
        )
        for v in videos:
            channel_title = channel_by_id.get(v.channel_id)
            channel_title = channel_title.title if channel_title else ""
            video_type = "Short" if v.is_short else "Long"
            youtube_url = f"https://youtube.com/watch?v={v.id}"
            writer.writerow(
                [
                    v.id,
                    v.title or "",
                    channel_title,
                    v.channel_id,
                    v.last_vph or 0,
                    v.total_views or 0,
                    v.published_at.strftime("%Y-%m-%d %H:%M") if v.published_at else "",
                    video_type,
                    youtube_url,
                ]
            )
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return output.getvalue(), f"outliers_{timestamp}.csv"
