"""Use case: lista vídeos raspados do YouTube (dashboard)."""
from typing import Optional
from sqlalchemy.orm import Session

from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
from app.schemas.dashboard import ScrapedVideoItem


def _thumbnail_url(row) -> str | None:
    if getattr(row, "thumbnail_url", None):
        return (row.thumbnail_url or "").strip() or None
    vid = getattr(row, "video_id", None)
    if vid:
        return f"https://img.youtube.com/vi/{vid}/mqdefault.jpg"
    return None


class GetScrapedVideosUseCase:
    def __init__(self, db: Session):
        self._repo = ScrapedYouTubeRepository(db)

    def execute(
        self,
        limit: int = 80,
        niche: Optional[str] = None,
        subniche: Optional[str] = None,
        country: Optional[str] = None,
        search: Optional[str] = None,
        sort: str = "recent",
    ) -> list[ScrapedVideoItem]:
        rows = self._repo.list_recent(
            limit=limit,
            niche=niche,
            subniche=subniche,
            country=country,
            search=search,
            sort=sort if sort in ("recent", "title") else "recent",
        )
        return [
            ScrapedVideoItem(
                video_id=r.video_id,
                title=r.title,
                view_count_text=r.view_count_text,
                channel_title=r.channel_title,
                thumbnail_url=_thumbnail_url(r),
                source=r.source or "",
                country=r.country,
                scraped_at=r.scraped_at,
            )
            for r in rows
        ]
