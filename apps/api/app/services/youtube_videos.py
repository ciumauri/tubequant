"""
Busca vídeos recentes de um canal via YouTube Data API v3.
Usado pelo worker scraper para popular videos e metrics_history.
"""
from datetime import datetime
from typing import List, Optional

import httpx

from app.core.config import settings
from app.services.youtube_resolve import is_channel_id
from app.utils.discovery_published_at import parse_video_published_at
from app.services.youtube_search_live_data_api import _duration_seconds
from app.utils.youtube_video_format import classify_youtube_video_format

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"


def fetch_channel_videos(channel_id: str, api_key: Optional[str] = None, max_results: int = 50) -> List[dict]:
    """
    Busca os vídeos mais recentes de um canal (ordenados por data de publicação).
    Retorna lista de dicts com: id, title, published_at (datetime), thumbnail_url, view_count.
    Requer YOUTUBE_API_KEY. Custa ~100 (search) + 1 por vídeo (videos.list) em quota.
    """
    if not is_channel_id(channel_id):
        raise ValueError("channel_id inválido")

    # Se não foi passada API key, usa a do settings (fallback)
    if not api_key:
        api_key = (settings.youtube_api_key or "").strip()

    api_key = api_key.strip()
    if not api_key or len(api_key) < 10:
        raise ValueError("API key do YouTube não configurada. Configure em Configuração de Dados Híbridos.")

    # 1) search.list: vídeos do canal ordenados por data
    search_params = {
        "part": "id",
        "channelId": channel_id,
        "type": "video",
        "order": "date",
        "maxResults": min(max_results, 50),
        "key": api_key,
    }
    with httpx.Client(timeout=20.0) as client:
        search_resp = client.get(SEARCH_URL, params=search_params)
    if search_resp.status_code != 200:
        err = search_resp.json().get("error", {}) if search_resp.headers.get("content-type", "").startswith("application/json") else {}
        msg = err.get("message", search_resp.text)
        raise RuntimeError(f"YouTube search.list falhou: {msg}")

    search_data = search_resp.json()
    items = search_data.get("items") or []
    video_ids = []
    for it in items:
        vid = (it.get("id") or {}).get("videoId")
        if vid:
            video_ids.append(vid)

    if not video_ids:
        return []

    # 2) videos.list: snippet + statistics (em lotes de 50)
    results = []
    for i in range(0, len(video_ids), 50):
        batch_ids = video_ids[i : i + 50]
        vid_params = {
            "part": "snippet,statistics",
            "id": ",".join(batch_ids),
            "key": api_key,
        }
        with httpx.Client(timeout=20.0) as client:
            vid_resp = client.get(VIDEOS_URL, params=vid_params)
        if vid_resp.status_code != 200:
            continue
        vid_data = vid_resp.json()
        for v in vid_data.get("items") or []:
            vid_id = v.get("id")
            if not vid_id:
                continue
            snippet = v.get("snippet") or {}
            stats = v.get("statistics") or {}
            thumbnails = snippet.get("thumbnails") or {}
            thumb = thumbnails.get("default") or thumbnails.get("medium") or thumbnails.get("high") or {}
            published_str = (snippet.get("publishedAt") or "").strip()
            try:
                published_at = datetime.fromisoformat(published_str.replace("Z", "+00:00")) if published_str else None
            except (ValueError, TypeError):
                published_at = None
            try:
                view_count = int(stats.get("viewCount") or 0)
            except (TypeError, ValueError):
                view_count = 0
            results.append({
                "id": vid_id,
                "title": (snippet.get("title") or "").strip() or None,
                "published_at": published_at,
                "thumbnail_url": (thumb.get("url") or "").strip() or None,
                "view_count": view_count,
            })

    return results


def fetch_video_statistics(video_ids: list[str], api_key: Optional[str] = None) -> dict[str, int]:
    """
    Busca view_count para uma lista de video IDs.
    Retorna dict {video_id: view_count}. Vídeos não encontrados ficam de fora.
    Custa 1 unidade de quota por request (até 50 IDs por request).
    """
    data = fetch_video_and_channel_data(video_ids, api_key)
    return {vid: info["view_count"] for vid, info in data.items()}


def fetch_channel_subscriber_counts(channel_ids: list[str], api_key: Optional[str] = None) -> dict[str, int]:
    """
    Busca subscriber_count para uma lista de channel IDs.
    Retorna dict {channel_id: subscriber_count}. Canais não encontrados ficam de fora.
    Custa 1 unidade de quota por request (até 50 IDs por request).
    """
    if not channel_ids:
        return {}
    if not api_key:
        api_key = (settings.youtube_api_key or "").strip()
    if not api_key or len(api_key) < 10:
        return {}

    result: dict[str, int] = {}
    unique_ids = list(dict.fromkeys(c for c in channel_ids if c))
    for i in range(0, len(unique_ids), 50):
        batch = unique_ids[i : i + 50]
        params = {"part": "statistics", "id": ",".join(batch), "key": api_key}
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(CHANNELS_URL, params=params)
            if resp.status_code != 200:
                continue
            for ch in (resp.json().get("items") or []):
                cid = ch.get("id")
                if not cid:
                    continue
                try:
                    result[cid] = int((ch.get("statistics") or {}).get("subscriberCount") or 0)
                except (TypeError, ValueError):
                    result[cid] = 0
        except Exception:
            continue
    return result


def fetch_video_and_channel_data(
    video_ids: list[str], api_key: Optional[str] = None
) -> dict[str, dict]:
    """
    Busca view_count e channel_id para uma lista de video IDs.
    Retorna dict {video_id: {"view_count": int, "channel_id": str | None}}.
    """
    if not video_ids:
        return {}
    if not api_key:
        api_key = (settings.youtube_api_key or "").strip()
    if not api_key or len(api_key) < 10:
        return {}

    result: dict[str, dict] = {}
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        params = {
            "part": "statistics,snippet,contentDetails",
            "id": ",".join(batch),
            "key": api_key,
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(VIDEOS_URL, params=params)
            if resp.status_code != 200:
                continue
            for v in (resp.json().get("items") or []):
                vid = v.get("id")
                if not vid:
                    continue
                stats = v.get("statistics") or {}
                snippet = v.get("snippet") or {}
                cd = v.get("contentDetails") or {}
                try:
                    vc = int(stats.get("viewCount") or 0)
                except (TypeError, ValueError):
                    vc = 0
                ch_id = (snippet.get("channelId") or "").strip() or None
                pub_raw = snippet.get("publishedAt") or ""
                published_at = parse_video_published_at(published_time_text=pub_raw)
                ds = _duration_seconds(str(cd.get("duration") or ""))
                vf = classify_youtube_video_format(
                    duration_seconds=ds,
                    title=snippet.get("title"),
                    description=snippet.get("description"),
                )
                lang = (
                    str(
                        snippet.get("defaultAudioLanguage")
                        or snippet.get("defaultLanguage")
                        or ""
                    )
                    .strip()[:16]
                    or None
                )
                result[vid] = {
                    "view_count": vc,
                    "channel_id": ch_id,
                    "published_at": published_at,
                    "duration_seconds": ds,
                    "video_format": vf,
                    "is_short": vf == "short",
                    "default_language": lang,
                    "title": snippet.get("title"),
                }
        except Exception:
            continue
    return result
