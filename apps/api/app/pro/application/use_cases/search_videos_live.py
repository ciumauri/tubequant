"""Use case: busca de vídeos no YouTube em tempo real (sem salvar no banco)."""

from typing import Optional

from sqlalchemy.orm import Session

from app.schemas.dashboard import ScrapedVideoItem, SearchVideosLiveResponse
from app.services.magic_score_service import calculate_magic_score, is_outlier
from app.services.youtube_scraper import (
    build_search_sp,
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
                published_time_text=v.get("published_time_text"),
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
        date_range: Optional[str] = None,
        sort_by: Optional[str] = None,
        channel_size: Optional[str] = None,
        youtube_api_key: Optional[str] = None,
    ) -> SearchVideosLiveResponse:
        """
        Executa busca no YouTube. Filtros (search_type, min_views, max_views,
        date_range, sort_by, channel_size) são aplicados aos resultados antes de retornar.
        date_range: last_hour | today | this_week | this_month | this_year
        sort_by: relevance | upload_date | views | rating
        channel_size: 0-10k | 10k-100k | 100k-1m | 1m+
        """
        import time
        from app.services.youtube_scraper import DELAY_BETWEEN_REQUESTS_SEC

        limit = min(limit, 50)
        favorited_ids = self._get_favorited_ids(launch_id, user_id)
        has_filters = search_type in ("videos", "shorts") or (min_views and min_views > 0) or (max_views and max_views > 0)
        sp = build_search_sp(sort_by=sort_by, date_range=date_range)

        if continuation:
            raw, next_token = scrape_youtube_search_continuation(
                continuation, api_key=None, max_videos=limit, country=country
            )
        else:
            if not query or not query.strip():
                return SearchVideosLiveResponse(videos=[], next_token=None)
            raw, next_token, _ = scrape_youtube_search_first_page(
                query.strip(), max_videos=limit, country=country, sp=sp
            )

        all_raw = list(raw)
        cont_token = next_token
        extra_pages = 0
        max_extra = 6  # Busca até 6 páginas extras quando filtros retornam vazio

        while has_filters and cont_token and extra_pages < max_extra:
            items_so_far = _raw_to_items(all_raw, query.strip() if query else "", country, favorited_ids)
            filtered = self._apply_filters(items_so_far, search_type, min_views, max_views)
            if filtered:
                break
            time.sleep(DELAY_BETWEEN_REQUESTS_SEC)
            more, cont_token = scrape_youtube_search_continuation(
                cont_token, api_key=None, max_videos=limit, country=country
            )
            if not more:
                break
            seen = {v.get("video_id") for v in all_raw}
            for v in more:
                vid = (v.get("video_id") or "").strip()
                if vid and vid not in seen:
                    seen.add(vid)
                    all_raw.append(v)
            next_token = cont_token
            extra_pages += 1

        items = _raw_to_items(all_raw, query.strip() if query else "", country, favorited_ids)
        items = self._enrich_with_youtube_api(items, min_views, max_views, youtube_api_key)
        items = self._apply_filters(items, search_type, min_views, max_views, channel_size)
        return SearchVideosLiveResponse(videos=items, next_token=next_token)

    def _enrich_with_youtube_api(
        self,
        items: list[ScrapedVideoItem],
        min_views: Optional[int],
        max_views: Optional[int],
        youtube_api_key: Optional[str],
    ) -> list[ScrapedVideoItem]:
        """
        Enriquece via YouTube Data API: view_count (para filtros) e channel_sub_count
        (para Magic Score e selo Outlier). Ativado quando há API key.
        """
        if not youtube_api_key or len(youtube_api_key.strip()) < 10:
            return items
        video_ids = [it.video_id for it in items]
        if not video_ids:
            return items

        from app.services.youtube_videos import fetch_channel_subscriber_counts, fetch_video_and_channel_data

        video_data = fetch_video_and_channel_data(video_ids, api_key=youtube_api_key)
        if not video_data:
            return items

        channel_ids = [d["channel_id"] for d in video_data.values() if d.get("channel_id")]
        sub_counts = fetch_channel_subscriber_counts(channel_ids, api_key=youtube_api_key) if channel_ids else {}

        out = []
        for it in items:
            data = video_data.get(it.video_id)
            if not data:
                out.append(it)
                continue
            vc = data.get("view_count", 0)
            ch_id = data.get("channel_id")
            ch_subs = sub_counts.get(ch_id) if ch_id else None

            # Usar view_count da API se o scraper não retornou
            new_vc = it.view_count if it.view_count is not None else vc
            new_vc_text = it.view_count_text if it.view_count_text else str(new_vc) if new_vc else None

            # Recalcular Magic Score e Outlier com channel_sub_count
            magic = calculate_magic_score(new_vc, ch_subs) if new_vc else None
            outlier = is_outlier(new_vc, ch_subs) if (new_vc and ch_subs) else False

            out.append(
                it.model_copy(
                    update={
                        "view_count": new_vc,
                        "view_count_text": new_vc_text,
                        "magic_score": magic,
                        "is_outlier": outlier,
                        "channel_sub_count": ch_subs,
                    }
                )
            )
        return out

    def _apply_filters(
        self,
        items: list[ScrapedVideoItem],
        search_type: Optional[str],
        min_views: Optional[int],
        max_views: Optional[int],
        channel_size: Optional[str] = None,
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
        if channel_size:
            _channel_size_bounds = {
                '0-10k':    (0, 10_000),
                '10k-100k': (10_000, 100_000),
                '100k-1m':  (100_000, 1_000_000),
                '1m+':      (1_000_000, None),
            }
            bounds = _channel_size_bounds.get(channel_size)
            if bounds:
                lo, hi = bounds
                filtered = [v for v in out if v.channel_sub_count is not None and (v.channel_sub_count or 0) >= lo and (hi is None or (v.channel_sub_count or 0) < hi)]
                if filtered:
                    out = filtered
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
