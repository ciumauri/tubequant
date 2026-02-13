"""
Scraper real do YouTube: busca páginas do site (ex.: resultados de busca),
extrai dados do JSON embutido (ytInitialData) — sem usar a API oficial.
Retorna vídeos com id, título, views, canal.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

import requests

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
SEARCH_URL = "https://www.youtube.com/results"
MAX_VIDEOS_DEFAULT = 50
MAX_PER_QUERY = 40
TRENDING_QUERY = "trending videos hoje"
DELAY_BETWEEN_REQUESTS_SEC = 1.2


def _extract_yt_initial_data(html: str) -> dict | None:
    start = html.find("var ytInitialData = ")
    if start == -1:
        return None
    start += len("var ytInitialData = ")
    depth = 0
    i = start
    begin = -1
    while i < len(html):
        c = html[i]
        if c == "{":
            if depth == 0:
                begin = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0 and begin != -1:
                try:
                    return json.loads(html[begin : i + 1])
                except json.JSONDecodeError:
                    return None
        i += 1
    return None


def _pick_thumbnail_url(thumbnails: list[dict] | None) -> str | None:
    """Escolhe a melhor URL de thumbnail (maior largura razoável)."""
    if not thumbnails:
        return None
    with_url = [(t.get("width") or 0, t.get("url")) for t in thumbnails if t.get("url")]
    if not with_url:
        return None
    with_url.sort(key=lambda x: x[0], reverse=True)
    url = (with_url[0][1] or "").strip()
    return url or None


def _parse_video_renderer(vr: dict) -> dict | None:
    video_id = vr.get("videoId")
    if not video_id:
        return None
    title_obj = vr.get("title") or {}
    title = ""
    for run in (title_obj.get("runs") or [])[:1]:
        title = (run.get("text") or "").strip()
        break
    view_count_text = ""
    for run in (vr.get("viewCountText", {}).get("runs") or [])[:1]:
        view_count_text = (run.get("text") or "").strip()
        break
    owner = vr.get("ownerText", {}) or {}
    channel_title = ""
    for run in (owner.get("runs") or [])[:1]:
        channel_title = (run.get("text") or "").strip()
        break
    thumbs = vr.get("thumbnails") or {}
    thumb_list = thumbs.get("thumbnails") if isinstance(thumbs.get("thumbnails"), list) else None
    thumbnail_url = _pick_thumbnail_url(thumb_list)
    return {
        "video_id": video_id,
        "title": title or None,
        "view_count_text": view_count_text or None,
        "channel_title": channel_title or None,
        "thumbnail_url": thumbnail_url,
    }


def _dig_video_renderers(obj: Any, out: list[dict], seen_ids: set[str], limit: int) -> None:
    if len(out) >= limit:
        return
    if isinstance(obj, dict):
        if "videoRenderer" in obj:
            parsed = _parse_video_renderer(obj["videoRenderer"])
            if parsed and parsed["video_id"] not in seen_ids:
                seen_ids.add(parsed["video_id"])
                out.append(parsed)
            return
        for v in obj.values():
            _dig_video_renderers(v, out, seen_ids, limit)
    elif isinstance(obj, list):
        for item in obj:
            _dig_video_renderers(item, out, seen_ids, limit)


def scrape_youtube_search(
    query: str,
    max_videos: int = MAX_VIDEOS_DEFAULT,
    country: str | None = None,
) -> list[dict]:
    """
    Raspa a página de busca do YouTube (results?search_query=...) e extrai
    vídeos do JSON embutido (ytInitialData). Não usa API oficial.
    country: código ISO (ex: BR, US) para gl=; resultados tendem ao país.

    Retorna lista de dicts: video_id, title, view_count_text, channel_title, thumbnail_url.
    """
    params: dict[str, str] = {"search_query": query}
    if country and len(country) >= 2:
        params["gl"] = str(country).upper()[:2]
    headers = {"User-Agent": USER_AGENT}
    resp = requests.get(SEARCH_URL, params=params, headers=headers, timeout=20)
    resp.raise_for_status()
    data = _extract_yt_initial_data(resp.text)
    if not data:
        return []
    out: list[dict] = []
    _dig_video_renderers(data, out, set(), max_videos)
    return out


def run_youtube_trending_scrape(db: "Session") -> int:
    """
    Raspa vídeos do YouTube por nichos + trending: várias buscas (trending e um termo
    por nicho do banco), deduplica por video_id, salva em scraped_youtube_videos.
    Retorna o total de itens inseridos. Sem API oficial.
    """
    import time
    from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
    from app.repositories.niche_repository import NicheRepository

    repo = ScrapedYouTubeRepository(db)
    niche_repo = NicheRepository(db)
    niches = niche_repo.get_all()
    seen_ids: set[str] = set()
    total = 0

    # 1) Trending geral
    trending_list = []
    for v in scrape_youtube_search(TRENDING_QUERY, max_videos=MAX_PER_QUERY):
        vid = (v.get("video_id") or "").strip()
        if vid and vid not in seen_ids:
            seen_ids.add(vid)
            trending_list.append(v)
    if trending_list:
        total += repo.add_many(trending_list, source="trending")
    time.sleep(DELAY_BETWEEN_REQUESTS_SEC)

    # 2) Uma busca por nicho (vídeos em alta por nicho)
    for niche in niches[:12]:
        name = (niche.name or "").strip()
        if not name:
            continue
        query = f"{name} trending"
        try:
            items = scrape_youtube_search(query, max_videos=MAX_PER_QUERY)
            batch = []
            for v in items:
                vid = (v.get("video_id") or "").strip()
                if vid and vid not in seen_ids:
                    seen_ids.add(vid)
                    batch.append(v)
            if batch:
                total += repo.add_many(batch, source=name)
        except Exception:
            continue
        time.sleep(DELAY_BETWEEN_REQUESTS_SEC)

    return total
