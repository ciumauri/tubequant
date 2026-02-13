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
    return {
        "video_id": video_id,
        "title": title or None,
        "view_count_text": view_count_text or None,
        "channel_title": channel_title or None,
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


def scrape_youtube_search(query: str, max_videos: int = MAX_VIDEOS_DEFAULT) -> list[dict]:
    """
    Raspa a página de busca do YouTube (results?search_query=...) e extrai
    vídeos do JSON embutido (ytInitialData). Não usa API oficial.

    Retorna lista de dicts: video_id, title, view_count_text, channel_title.
    """
    params = {"search_query": query}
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
    Raspa vídeos do YouTube (página de busca "trending"), salva na tabela
    scraped_youtube_videos e retorna a quantidade inserida.
    Usado pelo scheduler/run-now; não usa API oficial.
    """
    from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository

    videos = scrape_youtube_search("trending videos hoje", max_videos=50)
    if not videos:
        return 0
    repo = ScrapedYouTubeRepository(db)
    return repo.add_many(videos, source="search_trending")
