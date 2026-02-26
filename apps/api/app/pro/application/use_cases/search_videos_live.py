"""Use case: busca de vídeos no YouTube em tempo real (sem salvar no banco)."""

from typing import Optional

from sqlalchemy.orm import Session

from app.schemas.dashboard import ScrapedVideoItem
from app.services.magic_score_service import calculate_magic_score, is_outlier
from app.services.youtube_scraper import scrape_youtube_search
from app.utils.view_count_parser import parse_view_count_text


def _thumbnail_url(video_id: str, thumb: str | None) -> str | None:
    if thumb and thumb.strip():
        return thumb.strip()
    return f"https://img.youtube.com/vi/{video_id}/mqdefault.jpg"


class SearchVideosLiveUseCase:
    """Busca vídeos no YouTube em tempo real. Não persiste no banco."""

    def __init__(self, db: Session):
        self._db = db

    def execute(
        self,
        query: str,
        country: Optional[str] = None,
        limit: int = 50,
        launch_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> list[ScrapedVideoItem]:
        """
        Executa busca no YouTube e retorna resultados com Magic Score.
        Não salva no banco. launch_id/user_id opcionais para is_favorited.
        """
        if not query or not query.strip():
            return []

        raw = scrape_youtube_search(
            query=query.strip(),
            max_videos=min(limit, 50),
            country=country,
        )

        favorited_ids: set[str] = set()
        if launch_id and user_id:
            from app.repositories.outlier_favorite_repository import OutlierFavoriteRepository
            fav_repo = OutlierFavoriteRepository(self._db)
            favorited_ids = fav_repo.get_favorited_video_ids(user_id, launch_id)

        result = []
        seen_ids: set[str] = set()
        for v in raw:
            video_id = (v.get("video_id") or "").strip()
            if not video_id or video_id in seen_ids:
                continue
            seen_ids.add(video_id)

            view_count_text = v.get("view_count_text")
            view_count = parse_view_count_text(view_count_text)
            channel_sub_count = None  # Scraper não retorna; Outlier não calculável em tempo real
            magic = calculate_magic_score(view_count, channel_sub_count) if view_count else None
            outlier = is_outlier(view_count, channel_sub_count) if (view_count and channel_sub_count) else False

            result.append(
                ScrapedVideoItem(
                    video_id=video_id,
                    title=v.get("title"),
                    view_count_text=view_count_text,
                    channel_title=v.get("channel_title"),
                    thumbnail_url=_thumbnail_url(video_id, v.get("thumbnail_url")),
                    source=query.strip()[:64],
                    country=country,
                    scraped_at=None,
                    magic_score=magic,
                    is_outlier=outlier,
                    is_favorited=video_id in favorited_ids,
                )
            )

        return result
