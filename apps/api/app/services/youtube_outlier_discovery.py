"""
Outliers / vídeos em destaque via **YouTube Data API v3** (tempo real).

Não usa tabelas `videos` / `channels` do TubeQuant. Chave: utilizador (Híbridos) ou ``YOUTUBE_API_KEY``.
Pedidos paginados à API para ampliar candidatos. Multiplicador = views do vídeo ÷ inscritos públicos.
"""
from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import httpx

from app.utils.discovery_video_heuristics import candidate_passes_post_filters
from app.utils.youtube_video_format import (
    classify_youtube_video_format,
    title_or_description_indicates_short,
)

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"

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

# Evita um único canal dominar a página (estilo feed de concorrentes)
MAX_VIDEOS_PER_CHANNEL = 4

# Multiplicador = views do vídeo / inscritos públicos do canal (YouTube pode ocultar inscritos).
# Sem ``multiplier_from`` e com ``outliers_only=true``, mínimo de views por inscrito.
DEFAULT_OUTLIER_MIN_MULTIPLIER = 2.0

# Páginas YouTube (50 itens cada) — chart/search ``nextPageToken``.
# Pool pequeno = poucos outliers depois de filtros; ampliar até cap de quota razoável.
MAX_YOUTUBE_FETCH_PAGES = 28
MAX_RAW_CANDIDATES = 2000

# Igual ideia ao Explorador de Vídeo (search-videos-live): inscritos ocultos na Data API
# → raspar watch/canal para calcular views÷inscritos.
SUBSCRIBER_SCRAPE_MAX_CHANNELS = 120

# Só tratar como "clip musical" a filtrar até ~10 min; mixes/longos (ex. MPB 2h) não entram.
EXCLUDE_MUSIC_MAX_DURATION_SEC = 600


def _recency_published_after(recency: Recency) -> datetime | None:
    now = datetime.now(timezone.utc)
    if recency == "all_time":
        return None
    if recency == "year":
        return now - timedelta(days=365)
    if recency == "6months":
        return now - timedelta(days=180)
    if recency == "3months":
        return now - timedelta(days=90)
    if recency == "month":
        return now - timedelta(days=30)
    return None


def _parse_iso8601_duration(iso: str | None) -> int | None:
    if not iso or not isinstance(iso, str):
        return None
    h = m = s = 0
    for n, u in re.findall(r"(\d+)([HMS])", iso):
        v = int(n)
        if u == "H":
            h = v
        elif u == "M":
            m = v
        elif u == "S":
            s = v
    return h * 3600 + m * 60 + s


def _thumb_video(snippet: dict) -> str:
    thumbs = snippet.get("thumbnails") or {}
    for key in ("high", "medium", "maxres", "standard", "default"):
        u = (thumbs.get(key) or {}).get("url")
        if u:
            return str(u).strip()
    return ""


def _snippet_indicates_youtube_shorts(snippet: dict) -> bool:
    """True se título/descrição sugerem upload como Short (#shorts / #short)."""
    return title_or_description_indicates_short(
        snippet.get("title"),
        snippet.get("description"),
    )


def _title_signals_music_style_upload(title: str | None) -> bool:
    """Heurísticas de título comuns em upload musical (letra, official, etc.)."""
    t = (title or "").strip().lower()
    if not t:
        return False
    if "official video" in t or "official audio" in t:
        return True
    if "vídeo oficial" in t or "video oficial" in t or "audio oficial" in t:
        return True
    if "(letra)" in t or "[letra]" in t or " - letra" in t or "| letra" in t:
        return True
    if "(lyrics)" in t or "[lyrics]" in t or " - lyrics" in t or "| lyrics" in t:
        return True
    # Padrão frequente em canais de letra: "ARTISTA - Faixa // Canal"
    if "//" in t and "lyric" in t:
        return True
    return False


def _channel_signals_music_brand(channel_title: str | None) -> bool:
    """Canal VEVO, Topic, ou nome focado em letras (ex.: * Lyrics)."""
    c = (channel_title or "").strip().lower()
    if not c:
        return False
    if "vevo" in c:
        return True
    if c.endswith(" - topic"):
        return True
    if re.search(r"\blyrics\b", c):
        return True
    return False


def _is_probable_music_for_exclusion(
    *,
    video_snippet: dict,
    channel_title: str | None,
    title: str | None,
    duration_seconds: int | None,
) -> bool:
    """
    Excluir “clip musical” curto quando ``exclude_music``.

    Vídeos longos (> ``EXCLUDE_MUSIC_MAX_DURATION_SEC``) não são filtrados por título/categoria
    (ex.: mix MPB 2h). Para duração desconhecida, mantém heurísticas (conservador para clips).
    """
    if duration_seconds is not None and duration_seconds > EXCLUDE_MUSIC_MAX_DURATION_SEC:
        return False
    cat = str(video_snippet.get("categoryId") or "").strip()
    if cat == "10":
        return True
    if _channel_signals_music_brand(channel_title):
        return True
    if _title_signals_music_style_upload(title):
        return True
    return False


def _diversify_by_channel(rows: list[dict[str, Any]], *, stop_at: int | None = None) -> list[dict[str, Any]]:
    """
    Percorre ``rows`` já ordenados e limita vídeos por canal.
    Se ``stop_at`` for definido, para ao atingir esse número de linhas na saída
    (útil para não construir listas enormes). Se for None, percorre todos os candidatos
    até esgotar — necessário para preencher a página quando os primeiros hits
    concentram-se em poucos canais.
    """
    per: dict[str, int] = {}
    out: list[dict[str, Any]] = []
    for r in rows:
        if stop_at is not None and len(out) >= stop_at:
            break
        cid = r["channel_id"]
        if per.get(cid, 0) >= MAX_VIDEOS_PER_CHANNEL:
            continue
        per[cid] = per.get(cid, 0) + 1
        out.append(r)
    return out


def _collect_ignored_youtube(
    *,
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
    sort_by: SortBy,
    exclude_niche_keywords: list[str],
) -> list[str]:
    ignored: list[str] = []
    if languages:
        ignored.append("language")
    if classification_quality:
        ignored.append("classification_quality")
    if exclude_niche_keywords:
        ignored.append("exclude_niche")
    if sort_by in ("revenue", "rpm"):
        ignored.append(f"sort_by:{sort_by}")
    return ignored


async def search_outlier_videos_youtube(
    *,
    api_key: str,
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
    api_key = api_key.strip()
    if not api_key or len(api_key) < 10:
        raise ValueError(
            "Chave YouTube Data API ausente. Configure em Dados Híbridos ou YOUTUBE_API_KEY no servidor."
        )

    order_desc = sort_order.lower() != "asc"
    published_after = _recency_published_after(recency)
    pa_str = None
    if published_after is not None:
        pa_str = published_after.strftime("%Y-%m-%dT%H:%M:%SZ")

    raw_items: list[dict[str, Any]] = []
    youtube_pages_fetched = 0

    async with httpx.AsyncClient(timeout=90.0) as client:
        if q and q.strip():
            page_token: str | None = None
            for _ in range(MAX_YOUTUBE_FETCH_PAGES):
                if len(raw_items) >= MAX_RAW_CANDIDATES:
                    break
                sp: dict[str, Any] = {
                    "part": "snippet",
                    "type": "video",
                    "maxResults": 50,
                    "regionCode": region_code,
                    "key": api_key,
                    "q": q.strip(),
                }
                if sort_by in ("views", "revenue", "rpm", "multiplier", "z_score", "vph"):
                    sp["order"] = "viewCount"
                else:
                    sp["order"] = "relevance"
                if pa_str:
                    sp["publishedAfter"] = pa_str
                if page_token:
                    sp["pageToken"] = page_token
                r = await client.get(SEARCH_URL, params=sp)
                if r.status_code != 200:
                    err = r.json().get("error", {}) if r.headers.get("content-type", "").startswith("application/json") else {}
                    if page_token:
                        break
                    raise RuntimeError(f"YouTube search falhou: {err.get('message', r.text)}")
                payload = r.json()
                youtube_pages_fetched += 1
                for it in payload.get("items") or []:
                    vid = (it.get("id") or {}).get("videoId")
                    sn = it.get("snippet") or {}
                    if vid:
                        raw_items.append({"id": vid, "snippet": sn})
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break
        else:
            # ``chart=mostPopular`` costuma devolver no máx. ~200 vídeos por região (API YouTube).
            page_token = None
            for _ in range(MAX_YOUTUBE_FETCH_PAGES):
                if len(raw_items) >= MAX_RAW_CANDIDATES:
                    break
                mp: dict[str, Any] = {
                    "part": "snippet,statistics,contentDetails",
                    "chart": "mostPopular",
                    "regionCode": region_code,
                    "maxResults": 50,
                    "key": api_key,
                }
                if page_token:
                    mp["pageToken"] = page_token
                r = await client.get(VIDEOS_URL, params=mp)
                if r.status_code != 200:
                    err = r.json().get("error", {}) if r.headers.get("content-type", "").startswith("application/json") else {}
                    if page_token:
                        break
                    raise RuntimeError(f"YouTube mostPopular falhou: {err.get('message', r.text)}")
                payload = r.json()
                youtube_pages_fetched += 1
                for it in payload.get("items") or []:
                    vid = it.get("id")
                    sn = it.get("snippet") or {}
                    st = it.get("statistics") or {}
                    cd = it.get("contentDetails") or {}
                    if vid:
                        raw_items.append(
                            {
                                "id": vid,
                                "snippet": sn,
                                "statistics": st,
                                "contentDetails": cd,
                            }
                        )
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break

    raw_items = raw_items[:MAX_RAW_CANDIDATES]

    seen_ids: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for row in raw_items:
        rid = row.get("id")
        if not rid or rid in seen_ids:
            continue
        seen_ids.add(rid)
        deduped.append(row)
    raw_items = deduped

    video_ids = list(dict.fromkeys([x["id"] for x in raw_items if x.get("id")]))
    if not video_ids:
        return _empty_response(offset, size, sort_by, api_key_source="youtube_data_api", exclude_music=exclude_music)

    # search.list não traz statistics — completar com videos.list
    need_stats_ids = [x["id"] for x in raw_items if "statistics" not in x]
    stats_by_id: dict[str, dict] = {}
    if need_stats_ids:
        async with httpx.AsyncClient(timeout=25.0) as client:
            for i in range(0, len(need_stats_ids), 50):
                batch = need_stats_ids[i : i + 50]
                vr = await client.get(
                    VIDEOS_URL,
                    params={
                        "part": "snippet,statistics,contentDetails",
                        "id": ",".join(batch),
                        "key": api_key,
                    },
                )
                if vr.status_code != 200:
                    err = vr.json().get("error", {}) if vr.headers.get("content-type", "").startswith("application/json") else {}
                    raise RuntimeError(f"YouTube videos.list falhou: {err.get('message', vr.text)}")
                for it in vr.json().get("items") or []:
                    stats_by_id[it["id"]] = it

    merged: list[dict[str, Any]] = []
    for row in raw_items:
        vid = row["id"]
        if "statistics" in row:
            merged.append(row)
        elif vid in stats_by_id:
            it = stats_by_id[vid]
            merged.append(
                {
                    "id": vid,
                    "snippet": it.get("snippet") or row.get("snippet") or {},
                    "statistics": it.get("statistics") or {},
                    "contentDetails": it.get("contentDetails") or {},
                }
            )

    channel_ids = list({m["snippet"].get("channelId") for m in merged if m.get("snippet", {}).get("channelId")})
    ch_map: dict[str, dict] = {}
    async with httpx.AsyncClient(timeout=30.0) as client:
        for i in range(0, len(channel_ids), 50):
            batch = channel_ids[i : i + 50]
            cr = await client.get(
                CHANNELS_URL,
                params={"part": "snippet,statistics", "id": ",".join(batch), "key": api_key},
            )
            if cr.status_code != 200:
                err = cr.json().get("error", {}) if cr.headers.get("content-type", "").startswith("application/json") else {}
                raise RuntimeError(f"YouTube channels.list falhou: {err.get('message', cr.text)}")
            for ch in cr.json().get("items") or []:
                ch_map[ch["id"]] = ch

    subs_scrape_need: dict[str, str] = {}
    for m in merged:
        sn = m.get("snippet") or {}
        cid = sn.get("channelId") or ""
        vid = m.get("id")
        if not cid or not vid:
            continue
        ch = ch_map.get(cid) or {}
        ch_st = ch.get("statistics") or {}
        raw_sub = ch_st.get("subscriberCount")
        if raw_sub is None or raw_sub == "":
            subs_scrape_need.setdefault(cid, vid)
    subs_scrape_map = dict(list(subs_scrape_need.items())[:SUBSCRIBER_SCRAPE_MAX_CHANNELS])
    subs_from_scrape: dict[str, int | None] = {}
    if subs_scrape_map:
        from app.services.youtube_scraper import scrape_channel_subscriber_counts

        subs_from_scrape = await asyncio.to_thread(scrape_channel_subscriber_counts, subs_scrape_map)

    candidates: list[dict[str, Any]] = []
    for it in merged:
        vid = it["id"]
        sn = it.get("snippet") or {}
        st = it.get("statistics") or {}
        cd = it.get("contentDetails") or {}
        cid = sn.get("channelId") or ""
        if not cid:
            continue
        ch = ch_map.get(cid) or {}
        ch_sn = ch.get("snippet") or {}
        ch_st = ch.get("statistics") or {}

        try:
            v_views = int(st.get("viewCount", 0) or 0)
        except (TypeError, ValueError):
            v_views = 0

        try:
            raw_sub = ch_st.get("subscriberCount")
            if raw_sub is None or raw_sub == "":
                sub_count = None
            else:
                sub_count = int(raw_sub)
        except (TypeError, ValueError):
            sub_count = None

        if sub_count is None and cid in subs_from_scrape:
            scraped = subs_from_scrape.get(cid)
            if isinstance(scraped, int) and scraped > 0:
                sub_count = scraped

        duration_seconds = _parse_iso8601_duration(cd.get("duration"))

        ratio: float | None = None
        if sub_count is not None and sub_count > 0:
            ratio = float(v_views) / float(sub_count)

        video_format = classify_youtube_video_format(
            duration_seconds=duration_seconds,
            title=sn.get("title"),
            description=sn.get("description"),
        )
        is_short = video_format == "short"

        pub_raw = sn.get("publishedAt") or ""
        published_at = None
        try:
            published_at = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            pass

        if published_after is not None and published_at is not None and published_at < published_after:
            continue

        if content_type == "video" and is_short:
            continue
        if content_type == "short" and not is_short:
            continue

        if exclude_music and _is_probable_music_for_exclusion(
            video_snippet=sn,
            channel_title=ch_sn.get("title"),
            title=sn.get("title"),
            duration_seconds=duration_seconds,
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

        default_floor = DEFAULT_OUTLIER_MIN_MULTIPLIER if outliers_only else 1.0
        min_m = float(multiplier_from) if multiplier_from is not None else float(default_floor)
        if ratio is None:
            continue
        if ratio < min_m:
            if outliers_only:
                continue
            if multiplier_from is not None and ratio < multiplier_from:
                continue

        if multiplier_to is not None and ratio is not None and ratio > multiplier_to:
            continue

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
        if dur_min_sec is not None and (duration_seconds is None or duration_seconds < dur_min_sec):
            continue
        if dur_max_sec is not None and (duration_seconds is None or duration_seconds > dur_max_sec):
            continue

        cat_id = None
        for cid_cat in (it.get("snippet") or {}).get("categoryId"), (sn.get("categoryId") if sn else None):
            if cid_cat:
                cat_id = str(cid_cat)
                break

        if not candidate_passes_post_filters(
            title=sn.get("title"),
            channel_title=ch_sn.get("title"),
            view_count=v_views,
            duration_seconds=duration_seconds,
            category_id=cat_id,
            video_format=video_format,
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
                "video_id": vid,
                "title": sn.get("title"),
                "channel_id": cid,
                "channel_title": ch_sn.get("title"),
                "thumbnail_url": _thumb_video(sn),
                "published_at": pub_raw or None,
                "total_views": v_views,
                "last_vph": None,
                "is_outlier": bool(outliers_only and ratio is not None and ratio >= min_m),
                "is_short": is_short,
                "subscriber_count": sub_count,
                "views_to_baseline_ratio": ratio,
                "_ratio": ratio if ratio is not None else 0.0,
                "_views": v_views,
                "_published": published_at,
            }
        )

    sort_applied = sort_by
    if sort_by == "multiplier":
        candidates.sort(key=lambda x: x["_ratio"], reverse=order_desc)
    elif sort_by in ("views", "revenue", "rpm"):
        sort_applied = "views" if sort_by in ("revenue", "rpm") else sort_by
        candidates.sort(key=lambda x: x["_views"], reverse=order_desc)
    elif sort_by == "published_at":
        candidates.sort(key=lambda x: (x["_published"] or datetime.min.replace(tzinfo=timezone.utc)), reverse=order_desc)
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

    return {
        "pagination": {"total": total, "from": offset, "size": size},
        "hits": hits,
        "meta": {
            "source": "youtube_data_api",
            "index_scope": "youtube_live",
            "max_videos_per_channel": MAX_VIDEOS_PER_CHANNEL,
            "youtube_pages_fetched": youtube_pages_fetched,
            "raw_video_candidates": len(raw_items),
            "candidates_after_filters": len(candidates),
            "outlier_min_multiplier_applied": float(
                multiplier_from
                if multiplier_from is not None
                else (DEFAULT_OUTLIER_MIN_MULTIPLIER if outliers_only else 1.0)
            ),
            "channels_subscriber_scraped": len(subs_scrape_map),
            "multiplier_metric": "views_per_subscriber",
            "short_detection": "snippet_hashtag_only",
            "exclude_music": exclude_music,
            "sort_requested": sort_by,
            "sort_applied": sort_applied,
            "ignored_filter_params": sorted(set(ignored)),
        },
    }


def _empty_response(
    offset: int,
    size: int,
    sort_by: SortBy,
    *,
    api_key_source: str,
    exclude_music: bool,
) -> dict[str, Any]:
    return {
        "pagination": {"total": 0, "from": offset, "size": size},
        "hits": [],
        "meta": {
            "source": api_key_source,
            "index_scope": "youtube_live",
            "max_videos_per_channel": MAX_VIDEOS_PER_CHANNEL,
            "sort_requested": sort_by,
            "sort_applied": sort_by,
            "ignored_filter_params": [],
            "exclude_music": exclude_music,
        },
    }
