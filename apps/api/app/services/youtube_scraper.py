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
TRENDING_URL = "https://www.youtube.com/feed/trending"
MAX_VIDEOS_DEFAULT = 50
MAX_PER_QUERY = 35
TRENDING_QUERY = "trending videos hoje"
# Duas buscas por nicho para pegar mais vídeos (não só uma página)
QUERY_SUFFIXES_PER_NICHE = ["trending", "viral"]
DELAY_BETWEEN_REQUESTS_SEC = 1.0

# Categorias/nichos do YouTube (fallback quando não conseguimos raspar a página de trending).
# Refletem as categorias que o YouTube usa (Music, Gaming, etc.) + termos populares de busca.
YOUTUBE_CATEGORIES = [
    "Music",
    "Gaming",
    "Sports",
    "News",
    "Entertainment",
    "Education",
    "Science & Technology",
    "Howto & Style",
    "People & Blogs",
    "Comedy",
    "Film & Animation",
    "Autos & Vehicles",
    "Pets & Animals",
    "Travel & Events",
    "Nonprofits & Activism",
    "Vlogs",
    "Tutorial",
    "Review",
    "Unboxing",
    "Reaction",
    "ASMR",
    "Fitness",
    "Culinária",
    "Finanças",
    "Tecnologia",
    "Games",
    "Futebol",
    "Música",
    "Humor",
    "Notícias",
]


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


def _dig_chip_labels(obj: Any, out: list[str], seen: set[str], max_labels: int = 50) -> None:
    """Extrai rótulos de chips (categorias) do JSON da página de trending."""
    if len(out) >= max_labels:
        return
    if isinstance(obj, dict):
        if "chipRenderer" in obj:
            chip = obj["chipRenderer"]
            title_obj = chip.get("title") or chip.get("content", {})
            if isinstance(title_obj, dict):
                for run in (title_obj.get("runs") or [])[:1]:
                    label = (run.get("text") or "").strip()
                    if label and label not in seen and len(label) < 80:
                        seen.add(label)
                        out.append(label)
            return
        for v in obj.values():
            _dig_chip_labels(v, out, seen, max_labels)
    elif isinstance(obj, list):
        for item in obj:
            _dig_chip_labels(item, out, seen, max_labels)


def get_categories_for_scrape(country: str | None = None) -> list[str]:
    """
    Retorna lista de categorias/nichos para buscar. Sempre usa YOUTUBE_CATEGORIES
    (muitos nichos); opcionalmente tenta juntar chips da página de trending.
    """
    categories = list(YOUTUBE_CATEGORIES)
    try:
        params: dict[str, str] = {}
        if country and len(country) >= 2:
            params["gl"] = str(country).upper()[:2]
        resp = requests.get(TRENDING_URL, params=params or None, headers={"User-Agent": USER_AGENT}, timeout=12)
        resp.raise_for_status()
        data = _extract_yt_initial_data(resp.text)
        if data:
            out: list[str] = []
            _dig_chip_labels(data, out, set())
            if out:
                seen = set(categories)
                for label in out:
                    if label and label not in seen and len(label) < 60:
                        seen.add(label)
                        categories.append(label)
    except Exception:
        pass
    return categories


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


DEFAULT_COUNTRIES = ["BR", "US"]


def run_youtube_trending_scrape(
    db: "Session",
    country_codes: list[str] | None = None,
) -> int:
    """
    Raspa vídeos do YouTube por país com MUITOS nichos e mais vídeos por busca.
    - Por país (gl): 2 buscas trending + 28 categorias (lista fixa + chips da página) + nichos/subnichos do DB.
    - Cada nicho/categoria: 2 buscas ("trending" e "viral") para não depender de uma só página.
    - Sempre usa YOUTUBE_CATEGORIES (Music, Gaming, etc.) para garantir dezenas de sources.
    Retorna o total de itens inseridos.
    """
    import time
    from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository

    countries = [c.upper()[:2] for c in (country_codes or DEFAULT_COUNTRIES) if c and len(c) >= 2]
    if not countries:
        countries = DEFAULT_COUNTRIES

    repo = ScrapedYouTubeRepository(db)
    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    db_niches = niche_repo.get_all()
    seen_per_country: dict[str, set[str]] = {c: set() for c in countries}
    total = 0

    for country in countries:
        seen_ids = seen_per_country[country]

        # 1) Categorias/nichos: sempre lista fixa + opcionalmente chips da página trending
        categories = get_categories_for_scrape(country)
        time.sleep(DELAY_BETWEEN_REQUESTS_SEC)

        # 2) Trending no país (duas buscas para mais vídeos)
        trending_list = []
        for q in [TRENDING_QUERY, "viral videos hoje"]:
            try:
                for v in scrape_youtube_search(q, max_videos=MAX_PER_QUERY, country=country):
                    vid = (v.get("video_id") or "").strip()
                    if vid and vid not in seen_ids:
                        seen_ids.add(vid)
                        trending_list.append(v)
            except Exception:
                pass
            time.sleep(DELAY_BETWEEN_REQUESTS_SEC)
        if trending_list:
            total += repo.add_many(trending_list, source="trending", country=country)
        time.sleep(DELAY_BETWEEN_REQUESTS_SEC)

        # 3) Várias buscas por categoria (2 sufixos por categoria = mais vídeos por nicho)
        for cat in categories[:28]:
            name = (cat or "").strip()
            if not name:
                continue
            batch = []
            for suffix in QUERY_SUFFIXES_PER_NICHE:
                try:
                    query = f"{name} {suffix}"
                    items = scrape_youtube_search(query, max_videos=MAX_PER_QUERY, country=country)
                    for v in items:
                        vid = (v.get("video_id") or "").strip()
                        if vid and vid not in seen_ids:
                            seen_ids.add(vid)
                            batch.append(v)
                except Exception:
                    pass
                time.sleep(DELAY_BETWEEN_REQUESTS_SEC)
            if batch:
                total += repo.add_many(
                    batch,
                    source=name,
                    country=country,
                    niche_id=None,
                    subniche_id=None,
                )

        # 4) Nichos do banco (Starter AI) — 2 buscas por nicho
        for niche in db_niches[:15]:
            name = (niche.name or "").strip()
            if not name:
                continue
            batch = []
            for suffix in QUERY_SUFFIXES_PER_NICHE:
                try:
                    items = scrape_youtube_search(f"{name} {suffix}", max_videos=MAX_PER_QUERY, country=country)
                    for v in items:
                        vid = (v.get("video_id") or "").strip()
                        if vid and vid not in seen_ids:
                            seen_ids.add(vid)
                            batch.append(v)
                except Exception:
                    pass
                time.sleep(DELAY_BETWEEN_REQUESTS_SEC)
            if batch:
                total += repo.add_many(
                    batch,
                    source=name,
                    country=country,
                    niche_id=niche.id,
                    subniche_id=None,
                )

        # 5) Subnichos do banco — 2 buscas por subnicho
        for niche in db_niches[:10]:
            subniches = subniche_repo.get_by_niche_id(niche.id)[:2]
            for sub in subniches:
                sub_name = (sub.name or "").strip()
                if not sub_name:
                    continue
                batch = []
                for suffix in QUERY_SUFFIXES_PER_NICHE:
                    try:
                        items = scrape_youtube_search(f"{sub_name} {suffix}", max_videos=MAX_PER_QUERY, country=country)
                        for v in items:
                            vid = (v.get("video_id") or "").strip()
                            if vid and vid not in seen_ids:
                                seen_ids.add(vid)
                                batch.append(v)
                    except Exception:
                        pass
                    time.sleep(DELAY_BETWEEN_REQUESTS_SEC)
                if batch:
                    total += repo.add_many(
                        batch,
                        source=f"{niche.name or ''} › {sub_name}".strip(" ›"),
                        country=country,
                        niche_id=niche.id,
                        subniche_id=sub.id,
                    )

    return total
