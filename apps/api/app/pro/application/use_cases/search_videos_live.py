"""Use case: busca de vídeos no YouTube em tempo real (sem salvar no banco)."""

from typing import Optional

from sqlalchemy.orm import Session

from app.schemas.dashboard import ScrapedVideoItem, SearchVideosLiveResponse
from app.services.magic_score_service import calculate_magic_score, is_outlier
from app.services.youtube_scraper import (
    scrape_youtube_search,
    scrape_youtube_search_continuation,
    scrape_youtube_search_first_page,
)
from app.utils.view_count_parser import parse_view_count_text


def _thumbnail_url(video_id: str, thumb: str | None) -> str | None:
    if thumb and thumb.strip():
        return thumb.strip()
    return f"https://img.youtube.com/vi/{video_id}/mqdefault.jpg"


def _raw_to_items(
    raw: list[dict],
    query: str,
    country: Optional[str],
    favorited_ids: set[str],
) -> list[ScrapedVideoItem]:
    result = []
    seen_ids: set[str] = set()
    for v in raw:
        video_id = (v.get("video_id") or "").strip()
        if not video_id or video_id in seen_ids:
            continue
        seen_ids.add(video_id)
        view_count_text = v.get("view_count_text")
        view_count = parse_view_count_text(view_count_text)
        channel_sub_count = None
        magic = calculate_magic_score(view_count, channel_sub_count) if view_count else None
        outlier = is_outlier(view_count, channel_sub_count) if (view_count and channel_sub_count) else False
        result.append(
            ScrapedVideoItem(
                video_id=video_id,
                title=v.get("title"),
                view_count_text=view_count_text,
                channel_title=v.get("channel_title"),
                thumbnail_url=_thumbnail_url(video_id, v.get("thumbnail_url")),
                source=query[:64],
                country=country,
                scraped_at=None,
                magic_score=magic,
                is_outlier=outlier,
                is_favorited=video_id in favorited_ids,
                view_count=view_count,
                is_short=v.get("is_short", False),
            )
        )
    return result


class SearchVideosLiveUseCase:
    """Busca vídeos no YouTube em tempo real. Não persiste no banco."""

    def __init__(self, db: Session):
        self._db = db

    def _get_favorited_ids(self, launch_id: Optional[str], user_id: Optional[str]) -> set[str]:
        if not launch_id or not user_id:
            return set()
        from app.repositories.outlier_favorite_repository import OutlierFavoriteRepository
        fav_repo = OutlierFavoriteRepository(self._db)
        return fav_repo.get_favorited_video_ids(user_id, launch_id)

    def execute(
        self,
        query: str,
        country: Optional[str] = None,
        limit: int = 50,
        launch_id: Optional[str] = None,
        user_id: Optional[str] = None,
        continuation: Optional[str] = None,
        search_type: Optional[str] = None,
        min_views: Optional[int] = None,
        max_views: Optional[int] = None,
    ) -> SearchVideosLiveResponse:
        """
        Executa busca no YouTube. Filtros (search_type, min_views, max_views) são
        aplicados aos resultados antes de retornar. Se continuation for passado,
        retorna a próxima página.
        """
        limit = min(limit, 50)
        favorited_ids = self._get_favorited_ids(launch_id, user_id)

        if continuation:
            raw, next_token = scrape_youtube_search_continuation(
                continuation, api_key=None, max_videos=limit, country=country
            )
        else:
            if not query or not query.strip():
                return SearchVideosLiveResponse(videos=[], next_token=None)
            raw, next_token, _ = scrape_youtube_search_first_page(
                query.strip(), max_videos=limit, country=country
            )

        items = _raw_to_items(raw, query.strip() if query else "", country, favorited_ids)
        items = self._apply_filters(items, search_type, min_views, max_views)
        return SearchVideosLiveResponse(videos=items, next_token=next_token)

    def _apply_filters(
        self,
        items: list[ScrapedVideoItem],
        search_type: Optional[str],
        min_views: Optional[int],
        max_views: Optional[int],
    ) -> list[ScrapedVideoItem]:
        out = items
        if search_type == "videos":
            out = [v for v in out if not (v.is_short or False)]
        elif search_type == "shorts":
            out = [v for v in out if v.is_short or False]
        if min_views is not None and min_views > 0:
            out = [v for v in out if (v.view_count or 0) >= min_views]
        if max_views is not None and max_views > 0:
            out = [v for v in out if (v.view_count or 0) <= max_views]
        return out

    def execute_all(
        self,
        query: str,
        country: Optional[str] = None,
        limit: int = 150,
        launch_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> list[ScrapedVideoItem]:
        """Busca todos os vídeos de uma vez (comportamento anterior, sem paginação)."""
        raw = scrape_youtube_search(
            query=query.strip(),
            max_videos=min(limit, 150),
            country=country,
        )
        favorited_ids = self._get_favorited_ids(launch_id, user_id)
        return _raw_to_items(raw, query.strip(), country, favorited_ids)
