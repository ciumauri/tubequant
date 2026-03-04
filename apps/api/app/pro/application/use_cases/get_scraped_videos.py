"""Use case: lista vídeos raspados do YouTube (dashboard)."""
from typing import Optional
from sqlalchemy.orm import Session

from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
from app.schemas.dashboard import ScrapedVideoItem
from app.services.magic_score_service import calculate_magic_score, is_outlier
from app.utils.view_count_parser import parse_view_count_text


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
        launch_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> list[ScrapedVideoItem]:
        rows = self._repo.list_recent(
            limit=limit,
            niche=niche,
            subniche=subniche,
            country=country,
            search=search,
            sort=sort if sort in ("recent", "title") else "recent",
        )
        favorited_ids: set[str] = set()
        if launch_id and user_id:
            from app.repositories.outlier_favorite_repository import OutlierFavoriteRepository
            fav_repo = OutlierFavoriteRepository(self._repo.db)
            favorited_ids = fav_repo.get_favorited_video_ids(user_id, launch_id)

        result = []
        for r in rows:
            view_count = getattr(r, "view_count", None) or parse_view_count_text(r.view_count_text)
            channel_sub_count = getattr(r, "channel_sub_count", None)
            magic = calculate_magic_score(view_count, channel_sub_count) if view_count else None
            outlier = is_outlier(view_count, channel_sub_count) if (view_count and channel_sub_count) else False
            result.append(
                ScrapedVideoItem(
                    video_id=r.video_id,
                    title=r.title,
                    view_count_text=r.view_count_text,
                    channel_title=r.channel_title,
                    thumbnail_url=_thumbnail_url(r),
                    source=r.source or "",
                    country=r.country,
                    scraped_at=r.scraped_at,
                    magic_score=magic,
                    is_outlier=outlier,
                    is_favorited=r.video_id in favorited_ids,
                )
            )
        return result
