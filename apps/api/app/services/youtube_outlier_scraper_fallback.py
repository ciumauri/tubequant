"""
Outliers via **scraper** (página de busca YouTube), sem YouTube Data API.

Usado quando não há chave em Híbridos nem ``YOUTUBE_API_KEY`` no servidor — o mesmo
stack do Explorador de Vídeo (``search-videos-live``): raspagem + inscritos por watch/canal.
"""
from __future__ import annotations

from typing import Any, Literal

from sqlalchemy.orm import Session

from app.pro.application.use_cases.search_videos_live import SearchVideosLiveUseCase, _raw_to_items
from app.services.youtube_outlier_discovery import (
    DEFAULT_OUTLIER_MIN_MULTIPLIER,
    MAX_VIDEOS_PER_CHANNEL,
    _collect_ignored_youtube,
    _diversify_by_channel,
    _is_probable_music_for_exclusion,
)
from app.services.youtube_scraper import TRENDING_QUERY, scrape_youtube_search
from app.utils.discovery_video_heuristics import candidate_passes_post_filters

Recency = Literal["all_time", "year", "6months", "3months", "month"]
ContentType = Literal["all", "video", "short"]
SortBy = Literal[
    "relevance",
    "views",
    "published_at",
    "z_score",
    "multiplier",
    "revenue",
    "rpm",
    "vph",
]

# Pool maior que uma única página de 50 (Explorador); scrape já faz continuation interno.
SCRAPER_MAX_RAW_VIDEOS = 200


def search_outlier_videos_scraper_fallback(
    db: Session,
    *,
    user_id: str,
    q: str | None,
    sort_by: SortBy,
    sort_order: str,
    recency: Recency,
    content_type: ContentType,
    region_code: str,
    subscribers_from: int | None,
    subscribers_to: int | None,
    views_from: int | None,
    views_to: int | None,
    multiplier_from: float | None,
    multiplier_to: float | None,
    outliers_only: bool,
    offset: int,
    size: int,
    monetization: bool | None,
    revenue_from: float | None,
    revenue_to: float | None,
    rpm_from: float | None,
    rpm_to: float | None,
    languages: list[str],
    classification_quality: str | None,
    classification_is_faceless: bool | None,
    duration_minutes_from: float | None,
    duration_minutes_to: float | None,
    exclude_niche_keywords: list[str],
    exclude_music: bool,
) -> dict[str, Any]:
    """
    Mesmo contrato JSON que ``search_outlier_videos_youtube`` (pagination, hits, meta).
    ``recency`` / duração em minutos: não aplicados ao HTML da busca (listados em ignored_filter_params).
    """
    order_desc = sort_order.lower() != "asc"
    country = (region_code or "BR").strip().upper()[:2] or "BR"
    query = (q or "").strip() or TRENDING_QUERY

    raw = scrape_youtube_search(query=query, max_videos=SCRAPER_MAX_RAW_VIDEOS, country=country)
    if not raw:
        return _empty_scraper(offset, size, sort_by, exclude_music=exclude_music)

    uc = SearchVideosLiveUseCase(db)
    items = _raw_to_items(raw, query, country, set())
    items = uc._enrich_with_channel_subs(items)

    search_type: str | None = None
    if content_type == "video":
        search_type = "videos"
    elif content_type == "short":
        search_type = "shorts"
    items = uc._apply_filters(items, search_type, None, None, None)

    default_floor = DEFAULT_OUTLIER_MIN_MULTIPLIER if outliers_only else 1.0
    min_m = float(multiplier_from) if multiplier_from is not None else float(default_floor)

    candidates: list[dict[str, Any]] = []
    for it in items:
        if not it.channel_id:
            continue
        v_views = int(it.view_count or 0)
        sub_count = it.channel_sub_count
        ratio = it.outlier_ratio

        if content_type == "video" and (it.is_short or False):
            continue
        if content_type == "short" and not (it.is_short or False):
            continue

        if exclude_music and _is_probable_music_for_exclusion(
            video_snippet={},
            channel_title=it.channel_title,
            title=it.title,
            duration_seconds=None,
        ):
            continue

        if subscribers_from is not None and sub_count is not None and sub_count < subscribers_from:
            continue
        if subscribers_to is not None and sub_count is not None and sub_count > subscribers_to:
            continue
        if views_from is not None and v_views < views_from:
            continue
        if views_to is not None and v_views > views_to:
            continue

        if ratio is None:
            continue
        if ratio < min_m:
            if outliers_only:
                continue
            if multiplier_from is not None and ratio < multiplier_from:
                continue
        if multiplier_to is not None and ratio is not None and ratio > multiplier_to:
            continue

        dur_sec = getattr(it, "duration_seconds", None)
        dur_min_sec = (
            int(float(duration_minutes_from) * 60)
            if duration_minutes_from is not None and float(duration_minutes_from) > 0
            else None
        )
        dur_max_sec = (
            int(float(duration_minutes_to) * 60)
            if duration_minutes_to is not None and float(duration_minutes_to) > 0
            else None
        )
        if dur_min_sec is not None and (dur_sec is None or int(dur_sec) < dur_min_sec):
            continue
        if dur_max_sec is not None and (dur_sec is None or int(dur_sec) > dur_max_sec):
            continue

        vf = getattr(it, "video_format", None) or ("short" if it.is_short else "long")
        if not candidate_passes_post_filters(
            title=it.title,
            channel_title=it.channel_title,
            view_count=v_views,
            duration_seconds=int(dur_sec) if dur_sec else None,
            category_id=getattr(it, "category_id", None),
            video_format=vf,
            monetization=monetization,
            revenue_from=revenue_from,
            revenue_to=revenue_to,
            rpm_from=rpm_from,
            rpm_to=rpm_to,
            classification_is_faceless=classification_is_faceless,
        ):
            continue

        candidates.append(
            {
                "video_id": it.video_id,
                "title": it.title,
                "channel_id": it.channel_id,
                "channel_title": it.channel_title,
                "thumbnail_url": it.thumbnail_url,
                "published_at": None,
                "total_views": v_views,
                "last_vph": None,
                "is_outlier": bool(outliers_only and ratio is not None and ratio >= min_m),
                "is_short": bool(it.is_short or False),
                "subscriber_count": sub_count,
                "views_to_baseline_ratio": ratio,
                "_ratio": float(ratio) if ratio is not None else 0.0,
                "_views": v_views,
                "_published": None,
            }
        )

    sort_applied = sort_by
    if sort_by == "multiplier":
        candidates.sort(key=lambda x: x["_ratio"], reverse=order_desc)
    elif sort_by in ("views", "revenue", "rpm"):
        sort_applied = "views" if sort_by in ("revenue", "rpm") else sort_by
        candidates.sort(key=lambda x: x["_views"], reverse=order_desc)
    elif sort_by == "published_at":
        sort_applied = "views"
        candidates.sort(key=lambda x: x["_views"], reverse=order_desc)
    elif sort_by in ("z_score", "vph"):
        candidates.sort(key=lambda x: x["_ratio"], reverse=order_desc)
    else:
        sort_applied = "multiplier"
        candidates.sort(key=lambda x: x["_ratio"], reverse=True)

    for c in candidates:
        c.pop("_ratio", None)
        c.pop("_views", None)
        c.pop("_published", None)

    diversified = _diversify_by_channel(candidates, stop_at=None)
    total = len(diversified)
    page = diversified[offset : offset + size]

    hits = [
        {
            "video_id": h["video_id"],
            "title": h["title"],
            "channel_id": h["channel_id"],
            "channel_title": h["channel_title"],
            "thumbnail_url": h["thumbnail_url"],
            "published_at": h["published_at"],
            "total_views": h["total_views"],
            "last_vph": h["last_vph"],
            "is_outlier": h["is_outlier"],
            "is_short": h["is_short"],
            "subscriber_count": h["subscriber_count"],
            "views_to_baseline_ratio": h["views_to_baseline_ratio"],
        }
        for h in page
    ]

    ignored = _collect_ignored_youtube(
        monetization=monetization,
        revenue_from=revenue_from,
        revenue_to=revenue_to,
        rpm_from=rpm_from,
        rpm_to=rpm_to,
        languages=languages,
        classification_quality=classification_quality,
        classification_is_faceless=classification_is_faceless,
        duration_minutes_from=duration_minutes_from,
        duration_minutes_to=duration_minutes_to,
        sort_by=sort_by,
        exclude_niche_keywords=exclude_niche_keywords,
    )
    if recency != "all_time":
        ignored = list(ignored) + ["recency"]

    return {
        "pagination": {"total": total, "from": offset, "size": size},
        "hits": hits,
        "meta": {
            "source": "youtube_scraper",
            "index_scope": "youtube_live_scrape",
            "max_videos_per_channel": MAX_VIDEOS_PER_CHANNEL,
            "youtube_pages_fetched": 0,
            "raw_video_candidates": len(raw),
            "candidates_after_filters": len(candidates),
            "outlier_min_multiplier_applied": float(
                multiplier_from
                if multiplier_from is not None
                else (DEFAULT_OUTLIER_MIN_MULTIPLIER if outliers_only else 1.0)
            ),
            "multiplier_metric": "views_per_subscriber",
            "short_detection": "scraper_html",
            "exclude_music": exclude_music,
            "sort_requested": sort_by,
            "sort_applied": sort_applied,
            "ignored_filter_params": sorted(set(ignored)),
            "scraper_query_used": query[:120],
            "channels_subscriber_scraped": 0,
        },
    }


def _empty_scraper(
    offset: int,
    size: int,
    sort_by: SortBy,
    *,
    exclude_music: bool,
) -> dict[str, Any]:
    return {
        "pagination": {"total": 0, "from": offset, "size": size},
        "hits": [],
        "meta": {
            "source": "youtube_scraper",
            "index_scope": "youtube_live_scrape",
            "max_videos_per_channel": MAX_VIDEOS_PER_CHANNEL,
            "sort_requested": sort_by,
            "sort_applied": sort_by,
            "ignored_filter_params": [],
            "exclude_music": exclude_music,
            "raw_video_candidates": 0,
            "candidates_after_filters": 0,
            "outlier_min_multiplier_applied": float(
                DEFAULT_OUTLIER_MIN_MULTIPLIER
            ),
            "multiplier_metric": "views_per_subscriber",
            "short_detection": "scraper_html",
            "youtube_pages_fetched": 0,
            "channels_subscriber_scraped": 0,
            "scraper_query_used": "",
        },
    }
