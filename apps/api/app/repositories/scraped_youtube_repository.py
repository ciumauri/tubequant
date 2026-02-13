"""Repository para vídeos raspados do YouTube."""
from sqlalchemy.orm import Session

from app.models.scraped_youtube_video import ScrapedYouTubeVideo


class ScrapedYouTubeRepository:
    def __init__(self, db: Session):
        self.db = db

    def add_many(
        self,
        items: list[dict],
        source: str = "search",
    ) -> int:
        """Insere vários vídeos raspados. items: list of dicts com video_id, title, view_count_text, channel_title."""
        count = 0
        for it in items:
            video_id = (it.get("video_id") or "").strip()
            if not video_id:
                continue
            row = ScrapedYouTubeVideo(
                video_id=video_id,
                title=it.get("title"),
                view_count_text=it.get("view_count_text"),
                channel_title=it.get("channel_title"),
                source=source,
            )
            self.db.add(row)
            count += 1
        if count:
            self.db.commit()
        return count
