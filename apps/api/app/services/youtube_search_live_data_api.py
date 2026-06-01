"""
Busca por palavra-chave via YouTube Data API v3 para o Explorador (search-videos-live).
Tokens de continuação são distintos dos do scraper HTML (prefixo dedicado).
"""
from __future__ import annotations

import base64
import re
from typing import Any

import httpx

SEARCH_LIST_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_LIST_URL = "https://www.googleapis.com/youtube/v3/videos"
CHANNELS_LIST_URL = "https://www.googleapis.com/youtube/v3/channels"

LIVE_SEARCH_CONT_PREFIX = "tubequant:ytlivepage:"


def pack_live_search_page_token(token: str | None) -> str | None:
    if not token:
        return None
    enc = base64.urlsafe_b64encode(token.encode("utf-8")).decode().rstrip("=")
    return f"{LIVE_SEARCH_CONT_PREFIX}{enc}"


def unpack_live_search_page_token(continuation: str) -> str | None:
    if not continuation.startswith(LIVE_SEARCH_CONT_PREFIX):
        return None
    b64 = continuation[len(LIVE_SEARCH_CONT_PREFIX) :]
    pad = "=" * (-len(b64) % 4)
    try:
        return base64.urlsafe_b64decode(b64 + pad).decode("utf-8")
    except Exception:
        return None


def is_live_search_data_api_continuation(continuation: str) -> bool:
    return continuation.startswith(LIVE_SEARCH_CONT_PREFIX)


def _duration_seconds(content_details_duration: str) -> int | None:
    d = (content_details_duration or "").strip().upper()
    if not d.startswith("PT"):
        return None
    h = re.search(r"(\d+)H", d)
    m = re.search(r"(\d+)M", d)
    s = re.search(r"(\d+)S", d)
    sec = int(s.group(1)) if s else 0
    min_ = int(m.group(1)) if m else 0
    hr = int(h.group(1)) if h else 0
    return hr * 3600 + min_ * 60 + sec


def _map_sort_to_api_order(sort_by: str | None) -> str:
    s = (sort_by or "relevance").lower()
    if s in ("upload_date", "date"):
        return "date"
    if s in ("views", "view_count"):
        return "viewCount"
    if s == "rating":
        return "rating"
    return "relevance"


def _published_after_rfc3339(date_range: str | None) -> str | None:
    if not date_range:
        return None
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    dr = {
        "last_hour": timedelta(hours=1),
        "today": timedelta(days=1),
        "this_week": timedelta(days=7),
        "this_month": timedelta(days=30),
        "three_months": timedelta(days=92),
        "six_months": timedelta(days=183),
        "this_year": timedelta(days=365),
    }.get(date_range)
    if not dr:
        return None
    return (now - dr).strftime("%Y-%m-%dT%H:%M:%SZ")


def search_videos_live_data_api_page(
    api_key: str,
    query: str,
    *,
    region_code: str | None = None,
    max_results: int = 50,
    page_token: str | None = None,
    sort_by: str | None = None,
    date_range: str | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """
    Uma página: ``search.list`` + ``videos.list``. Retorna (raw compatível com
    ``_raw_to_items``, ``nextPageToken`` da search.list).
    Lança ``RuntimeError`` se a API devolver erro.
    """
    max_results = max(1, min(int(max_results), 50))
    rc = (region_code or "BR").strip().upper()[:2] if region_code else None
    order = _map_sort_to_api_order(sort_by if (sort_by or "").lower() != "outlier" else "relevance")
    pub_after = _published_after_rfc3339(date_range)

    sparams: dict[str, str | int] = {
        "part": "snippet",
        "type": "video",
        "q": query.strip(),
        "maxResults": max_results,
        "key": api_key,
        "order": order,
    }
    if rc and len(rc) == 2:
        sparams["regionCode"] = rc
    if page_token:
        sparams["pageToken"] = page_token
    if pub_after:
        sparams["publishedAfter"] = pub_after

    with httpx.Client(timeout=25.0) as client:
        sresp = client.get(SEARCH_LIST_URL, params=sparams)
    if sresp.status_code != 200:
        err: dict[str, Any] = {}
        try:
            err = sresp.json()
        except Exception:
            pass
        msg = ""
        if isinstance(err, dict):
            msg = str((err.get("error") or {}).get("message") or sresp.text)
        else:
            msg = sresp.text
        raise RuntimeError(f"YouTube search.list falhou ({sresp.status_code}): {msg}")

    sdata = sresp.json()
    items = sdata.get("items") or []
    next_pt = sdata.get("nextPageToken")
    snippet_by_id: dict[str, dict[str, Any]] = {}
    ids: list[str] = []
    for it in items:
        rid = it.get("id")
        if isinstance(rid, dict):
            vid = str(rid.get("videoId") or "").strip()
        else:
            vid = str(rid or "").strip()
        if not vid:
            continue
        ids.append(vid)
        sn = it.get("snippet") or {}
        if isinstance(sn, dict):
            snippet_by_id[vid] = sn

    if not ids:
        return [], next_pt

    vparams = {"part": "statistics,contentDetails,snippet", "id": ",".join(ids), "key": api_key}
    with httpx.Client(timeout=25.0) as client:
        vresp = client.get(VIDEOS_LIST_URL, params=vparams)
    if vresp.status_code != 200:
        err = {}
        try:
            err = vresp.json()
        except Exception:
            pass
        msg = (err.get("error") or {}).get("message") if isinstance(err, dict) else vresp.text
        raise RuntimeError(f"YouTube videos.list falhou ({vresp.status_code}): {msg}")

    vitems = vresp.json().get("items") or []
    raw: list[dict[str, Any]] = []
    for vit in vitems:
        vid = str(vit.get("id") or "").strip()
        if not vid:
            continue
        stats = vit.get("statistics") or {}
        cd = vit.get("contentDetails") or {}
        sn = vit.get("snippet") or snippet_by_id.get(vid, {})
        if not isinstance(sn, dict):
            sn = {}
        try:
            views = int(stats.get("viewCount") or 0)
        except (TypeError, ValueError):
            views = 0
        title = sn.get("title")
        channel_title = sn.get("channelTitle")
        duration_iso = str(cd.get("duration") or "")
        ds = _duration_seconds(duration_iso)
        from app.utils.youtube_video_format import classify_youtube_video_format

        thumbs = sn.get("thumbnails") or {}
        if not isinstance(thumbs, dict):
            thumbs = {}
        thumb = None
        thumb_w: int | None = None
        thumb_h: int | None = None
        for k in ("high", "medium", "default"):
            t = thumbs.get(k)
            if isinstance(t, dict) and t.get("url"):
                thumb = str(t["url"])
                try:
                    thumb_w = int(t.get("width") or 0) or None
                    thumb_h = int(t.get("height") or 0) or None
                except (TypeError, ValueError):
                    pass
                break
        from app.utils.youtube_video_format import thumbnail_is_vertical

        video_format = classify_youtube_video_format(
            duration_seconds=ds,
            title=str(title) if title is not None else None,
            description=str(sn.get("description") or "") if sn else None,
            thumbnail_vertical=thumbnail_is_vertical(thumb_w, thumb_h),
        )
        ch_id = str(sn.get("channelId") or "").strip() or None
        published = sn.get("publishedAt") or ""
        cat_id = str(sn.get("categoryId") or "").strip() or None
        raw.append(
            {
                "video_id": vid,
                "title": title,
                "view_count_text": f"{views:,} views".replace(",", ".") if views else None,
                "view_count": views if views else None,
                "channel_title": channel_title,
                "channel_id": ch_id,
                "thumbnail_url": thumb,
                "duration_seconds": ds,
                "video_format": video_format,
                "is_short": video_format == "short",
                "thumbnail_width": thumb_w,
                "thumbnail_height": thumb_h,
                "thumbnail_vertical": thumbnail_is_vertical(thumb_w, thumb_h),
                "published_time_text": published,
                "category_id": cat_id,
            }
        )
    return raw, next_pt


def fetch_channels_snippet_batch(
    api_key: str, channel_ids: list[str]
) -> dict[str, dict[str, str | None]]:
    """
    Metadados do canal (channels.list snippet): país + idioma padrão (aba Sobre).
    """
    out: dict[str, dict[str, str | None]] = {}
    ids = list(dict.fromkeys(str(x).strip() for x in channel_ids if str(x).strip()))
    if not ids or not api_key:
        return out
    with httpx.Client(timeout=22.0) as client:
        for i in range(0, len(ids), 50):
            batch = ids[i : i + 50]
            r = client.get(
                CHANNELS_LIST_URL,
                params={"part": "snippet", "id": ",".join(batch), "key": api_key},
            )
            if r.status_code != 200:
                continue
            data = r.json() if r.content else {}
            for it in data.get("items") or []:
                cid = str(it.get("id") or "").strip()
                if not cid:
                    continue
                sn = it.get("snippet") or {}
                cc = sn.get("country")
                country = str(cc).strip().upper() if cc and len(str(cc).strip()) == 2 else None
                dl = sn.get("defaultLanguage")
                default_lang = (
                    str(dl).strip()[:16] if dl and str(dl).strip() else None
                )
                out[cid] = {"country": country, "default_language": default_lang}
    return out


def fetch_channels_country_batch(api_key: str, channel_ids: list[str]) -> dict[str, str | None]:
    """País do canal (snippet.country). Preferir ``fetch_channels_snippet_batch``."""
    meta = fetch_channels_snippet_batch(api_key, channel_ids)
    return {cid: row.get("country") for cid, row in meta.items()}


def fetch_channels_statistics_batch(
    api_key: str, channel_ids: list[str]
) -> dict[str, dict[str, int | None]]:
    """
    Estatísticas públicas do canal (até 50 ids por pedido).
    Chaves: subscriber_count, channel_total_views, channel_video_count (None se oculto/indisponível).
    """
    out: dict[str, dict[str, int | None]] = {}
    ids = list(dict.fromkeys(str(x).strip() for x in channel_ids if str(x).strip()))
    if not ids or not api_key:
        return out
    with httpx.Client(timeout=22.0) as client:
        for i in range(0, len(ids), 50):
            batch = ids[i : i + 50]
            r = client.get(
                CHANNELS_LIST_URL,
                params={"part": "statistics,snippet", "id": ",".join(batch), "key": api_key},
            )
            if r.status_code != 200:
                continue
            data = r.json() if r.content else {}
            for it in data.get("items") or []:
                cid = str(it.get("id") or "").strip()
                if not cid:
                    continue
                stats = it.get("statistics") or {}
                sn = it.get("snippet") or {}
                country = None
                cc = sn.get("country")
                if cc and len(str(cc).strip()) == 2:
                    country = str(cc).strip().upper()
                dl = sn.get("defaultLanguage")
                default_lang = (
                    str(dl).strip()[:16] if dl and str(dl).strip() else None
                )
                subs: int | None = None
                if not stats.get("hiddenSubscriberCount"):
                    try:
                        sc = stats.get("subscriberCount")
                        subs = int(sc) if sc is not None else None
                    except (TypeError, ValueError):
                        subs = None
                total_views: int | None = None
                video_count: int | None = None
                try:
                    tv = stats.get("viewCount")
                    total_views = int(tv) if tv is not None else None
                except (TypeError, ValueError):
                    total_views = None
                try:
                    vc = stats.get("videoCount")
                    video_count = int(vc) if vc is not None else None
                except (TypeError, ValueError):
                    video_count = None
                out[cid] = {
                    "subscriber_count": subs,
                    "channel_total_views": total_views,
                    "channel_video_count": video_count,
                    "country": country,
                    "default_language": default_lang,
                }
    return out


def fetch_channels_subscriber_counts_batch(
    api_key: str, channel_ids: list[str]
) -> dict[str, int | None]:
    """
    Inscritos por canal via Data API (até 50 ids por pedido).
    Retorna None quando o canal esconde o contador ou não veio na resposta.
    """
    stats_map = fetch_channels_statistics_batch(api_key, channel_ids)
    return {cid: row.get("subscriber_count") for cid, row in stats_map.items()}
