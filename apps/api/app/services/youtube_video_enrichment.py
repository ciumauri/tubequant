"""
Enriquecimento batch de vídeos YouTube (videos.list) para discovery / busca live.

O scraper HTML devolve título, views aproximadas e às vezes duração; este módulo
preenche duration_seconds, video_format, category_id, published_at e metadados
de canal de forma consistente antes do upsert no índice global.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.services.youtube_search_live_data_api import _duration_seconds
from app.utils.discovery_content_language import (
    language_from_youtube_snippet,
    prefer_localized_video_title,
    resolve_content_language,
)
from app.utils.discovery_published_at import parse_video_published_at
from app.utils.youtube_video_format import classify_youtube_video_format, thumbnail_is_vertical

logger = logging.getLogger(__name__)

VIDEOS_LIST_URL = "https://www.googleapis.com/youtube/v3/videos"


def _pick_thumbnail_from_snippet(snippet: dict) -> tuple[str | None, int | None, int | None]:
    thumbs = snippet.get("thumbnails") or {}
    if not isinstance(thumbs, dict):
        return None, None, None
    best: tuple[int, str, int, int] | None = None
    for t in thumbs.values():
        if not isinstance(t, dict):
            continue
        url = (t.get("url") or "").strip()
        if not url:
            continue
        w = int(t.get("width") or 0)
        h = int(t.get("height") or 0)
        area = w * h
        if best is None or area > best[0]:
            best = (area, url, w, h)
    if not best:
        return None, None, None
    _, url, w, h = best
    return url, (w or None), (h or None)


def fetch_videos_metadata_batch(
    api_key: str,
    video_ids: list[str],
) -> dict[str, dict[str, Any]]:
    """
    ``videos.list`` em lotes de 50. Retorna mapa video_id → metadados normalizados.
    """
    key = (api_key or "").strip()
    ids = list(dict.fromkeys(str(v).strip() for v in video_ids if str(v).strip()))
    if not key or len(key) < 10 or not ids:
        return {}

    out: dict[str, dict[str, Any]] = {}
    for i in range(0, len(ids), 50):
        batch = ids[i : i + 50]
        params = {
            "part": "statistics,contentDetails,snippet,localizations",
            "id": ",".join(batch),
            "key": key,
        }
        try:
            with httpx.Client(timeout=22.0) as client:
                resp = client.get(VIDEOS_LIST_URL, params=params)
            if resp.status_code != 200:
                logger.warning("videos.list enrichment %s: %s", resp.status_code, resp.text[:200])
                continue
            for vit in resp.json().get("items") or []:
                vid = str(vit.get("id") or "").strip()
                if not vid:
                    continue
                stats = vit.get("statistics") or {}
                cd = vit.get("contentDetails") or {}
                sn = vit.get("snippet") or {}
                if not isinstance(sn, dict):
                    sn = {}
                try:
                    views = int(stats.get("viewCount") or 0)
                except (TypeError, ValueError):
                    views = 0
                ds = _duration_seconds(str(cd.get("duration") or ""))
                title = sn.get("title")
                desc = sn.get("description")
                thumb_url, tw, th = _pick_thumbnail_from_snippet(sn)
                vertical = thumbnail_is_vertical(tw, th)
                vf = classify_youtube_video_format(
                    duration_seconds=ds,
                    title=str(title) if title else None,
                    description=str(desc) if desc else None,
                    thumbnail_vertical=vertical,
                )
                pub_raw = sn.get("publishedAt") or ""
                cat = str(sn.get("categoryId") or "").strip() or None
                lang_raw = language_from_youtube_snippet(sn)
                lang = lang_raw
                out[vid] = {
                    "view_count": views if views > 0 else None,
                    "duration_seconds": ds,
                    "video_format": vf,
                    "is_short": vf == "short",
                    "thumbnail_vertical": vertical,
                    "thumbnail_url": thumb_url,
                    "thumbnail_width": tw,
                    "thumbnail_height": th,
                    "title": title,
                    "channel_title": sn.get("channelTitle"),
                    "channel_id": (str(sn.get("channelId") or "").strip() or None),
                    "published_time_text": pub_raw,
                    "published_at": parse_video_published_at(published_time_text=pub_raw),
                    "category_id": cat,
                    "default_language": lang,
                    "youtube_snippet": sn,
                    "content_language": resolve_content_language(
                        api_language=lang,
                        title=str(title) if title else None,
                        snippet=sn,
                    ),
                }
        except Exception as exc:
            logger.warning("fetch_videos_metadata_batch: %s", exc)
    return out


def merge_metadata_into_raw_video(raw: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    """Funde metadados da API sobre o dict do scraper (não apaga sinais úteis do HTML)."""
    merged = dict(raw)
    scraper_short = bool(raw.get("shortViewCount") or raw.get("scraper_short_view_count"))

    for key in (
        "channel_title",
        "channel_id",
        "thumbnail_url",
        "category_id",
        "default_language",
        "published_time_text",
        "published_at",
    ):
        val = meta.get(key)
        if val is not None and val != "":
            merged[key] = val

    api_title = meta.get("title")
    if api_title is not None and str(api_title).strip():
        merged["title"] = prefer_localized_video_title(
            raw.get("title"),
            str(api_title),
            country=(raw.get("country") or meta.get("country")),
        )

    if meta.get("view_count") is not None:
        vc = int(meta["view_count"])
        merged["view_count"] = vc
        merged["view_count_text"] = f"{vc:,} views".replace(",", ".")

    ds = meta.get("duration_seconds")
    if ds is not None and int(ds) > 0:
        merged["duration_seconds"] = int(ds)

    vertical = meta.get("thumbnail_vertical")
    if vertical is None:
        vertical = thumbnail_is_vertical(
            raw.get("thumbnail_width"),
            raw.get("thumbnail_height"),
        )

    vf = classify_youtube_video_format(
        duration_seconds=merged.get("duration_seconds"),
        title=merged.get("title"),
        description=meta.get("description") or raw.get("description"),
        scraper_short_view_count=scraper_short,
        thumbnail_vertical=bool(vertical),
    )
    merged["video_format"] = vf
    merged["is_short"] = vf == "short"
    merged["thumbnail_vertical"] = bool(vertical)
    yt_sn = meta.get("youtube_snippet")
    merged["content_language"] = meta.get("content_language") or resolve_content_language(
        api_language=meta.get("default_language"),
        title=merged.get("title"),
        snippet=yt_sn if isinstance(yt_sn, dict) else None,
    )
    return merged


def enrich_raw_videos_list(
    raw: list[dict[str, Any]],
    api_key: str | None,
    *,
    max_videos: int = 500,
) -> list[dict[str, Any]]:
    """
    Enriquece lista de dicts do scraper com ``videos.list`` quando há chave API.
    Sem chave, normaliza só ``video_format`` a partir do que o HTML já trouxe.
    """
    if not raw:
        return raw
    slice_raw = raw[:max_videos]
    key = (api_key or "").strip()

    if key and len(key) >= 10:
        ids = [(r.get("video_id") or "").strip() for r in slice_raw]
        meta_map = fetch_videos_metadata_batch(key, ids)
        out: list[dict[str, Any]] = []
        for r in slice_raw:
            vid = (r.get("video_id") or "").strip()
            if vid and vid in meta_map:
                out.append(merge_metadata_into_raw_video(r, meta_map[vid]))
            else:
                out.append(_normalize_raw_without_api(r))
        return out + raw[max_videos:]

    return [_normalize_raw_without_api(r) for r in slice_raw] + raw[max_videos:]


def _normalize_raw_without_api(raw: dict[str, Any]) -> dict[str, Any]:
    """Quando não há Data API, classifica com duração/thumbnail do scraper."""
    merged = dict(raw)
    vertical = thumbnail_is_vertical(
        raw.get("thumbnail_width"),
        raw.get("thumbnail_height"),
    ) or bool(raw.get("thumbnail_vertical"))
    vf = classify_youtube_video_format(
        duration_seconds=raw.get("duration_seconds"),
        title=raw.get("title"),
        scraper_short_view_count=bool(raw.get("shortViewCount") or raw.get("scraper_short_view_count")),
        thumbnail_vertical=vertical,
    )
    merged["video_format"] = vf
    merged["is_short"] = vf == "short"
    merged["thumbnail_vertical"] = vertical
    return merged
