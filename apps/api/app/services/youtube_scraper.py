"""
Scraper real do YouTube: busca páginas do site (ex.: resultados de busca),
extrai dados do JSON embutido (ytInitialData) — sem usar a API oficial.
Retorna vídeos com id, título, views, canal.
"""

from __future__ import annotations

import json
import re
import time
from typing import TYPE_CHECKING, Any

import requests

from app.utils.youtube_video_format import (
    classify_youtube_video_format,
    thumbnail_is_vertical,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
SEARCH_URL = "https://www.youtube.com/results"
YOUTUBEI_SEARCH_URL = "https://www.youtube.com/youtubei/v1/search"
TRENDING_URL = "https://www.youtube.com/feed/trending"
MAX_VIDEOS_DEFAULT = 50
MAX_PER_QUERY = 35
MAX_CONTINUATION_PAGES = 6  # Máx. páginas extras via token (~20 vídeos/página)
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


def _extract_innertube_api_key(html: str) -> str | None:
    """Extrai INNERTUBE_API_KEY do HTML da página (necessário para requisições de continuação)."""
    match = re.search(r'"INNERTUBE_API_KEY"\s*:\s*"([^"]+)"', html)
    return match.group(1) if match else None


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
    meta = _pick_thumbnail_meta(thumbnails)
    return meta[0] if meta else None


def _pick_thumbnail_meta(
    thumbnails: list[dict] | None,
) -> tuple[str | None, int | None, int | None]:
    """URL + dimensões da melhor miniatura (para detetar 9:16)."""
    if not thumbnails:
        return None, None, None
    scored: list[tuple[int, str, int, int]] = []
    for t in thumbnails:
        url = (t.get("url") or "").strip()
        if not url:
            continue
        w = int(t.get("width") or 0)
        h = int(t.get("height") or 0)
        scored.append((w * h, url, w, h))
    if not scored:
        return None, None, None
    scored.sort(key=lambda x: x[0], reverse=True)
    _, url, w, h = scored[0]
    return url, (w or None), (h or None)


def _parse_length_seconds(length_text: str | None) -> int | None:
    """Converte '1:23' ou '0:15' em segundos. Retorna None se inválido."""
    if not length_text or not isinstance(length_text, str):
        return None
    parts = length_text.strip().split(":")
    if len(parts) == 1:
        try:
            return int(parts[0])
        except ValueError:
            return None
    if len(parts) == 2:
        try:
            return int(parts[0]) * 60 + int(parts[1])
        except ValueError:
            return None
    if len(parts) == 3:
        try:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        except ValueError:
            return None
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
    vct_obj = vr.get("viewCountText") or {}
    view_count_text = ""
    for run in (vct_obj.get("runs") or [])[:1]:
        view_count_text = (run.get("text") or "").strip()
        break
    if not view_count_text and isinstance(vct_obj.get("simpleText"), str):
        view_count_text = str(vct_obj.get("simpleText", "")).strip()
    if not view_count_text:
        acc = vct_obj.get("accessibility") or vct_obj.get("accessibilityData") or {}
        if isinstance(acc.get("label"), str):
            view_count_text = str(acc.get("label", "")).strip()
    if not view_count_text and vr.get("shortViewCount"):
        short_obj = vr.get("shortViewCount", {})
        if isinstance(short_obj, dict):
            for run in (short_obj.get("runs") or [])[:1]:
                view_count_text = (run.get("text") or "").strip()
                break
            if not view_count_text and short_obj.get("simpleText"):
                view_count_text = str(short_obj.get("simpleText", "")).strip()
    length_obj = vr.get("lengthText") or {}
    length_str = ""
    for run in (length_obj.get("runs") or [])[:1]:
        length_str = (run.get("text") or "").strip()
        break
    if not length_str and isinstance(length_obj.get("simpleText"), str):
        length_str = length_obj.get("simpleText", "").strip()
    secs = _parse_length_seconds(length_str)
    thumb_list = (vr.get("thumbnails") or {}).get("thumbnails")
    if not isinstance(thumb_list, list):
        thumb_list = None
    thumbnail_url, thumb_w, thumb_h = _pick_thumbnail_meta(thumb_list)
    video_format = classify_youtube_video_format(
        duration_seconds=secs,
        title=title or None,
        scraper_short_view_count=bool(vr.get("shortViewCount")),
        thumbnail_vertical=thumbnail_is_vertical(thumb_w, thumb_h),
    )
    owner = vr.get("ownerText", {}) or {}
    channel_title = ""
    channel_id: str | None = None
    for run in (owner.get("runs") or [])[:1]:
        channel_title = (run.get("text") or "").strip()
        nav = run.get("navigationEndpoint") or {}
        browse = nav.get("browseEndpoint") or {}
        cid = (browse.get("browseId") or "").strip()
        if cid:
            channel_id = cid
        break
    if thumbnail_url is None:
        thumbs = vr.get("thumbnails") or {}
        thumb_list_fb = thumbs.get("thumbnails") if isinstance(thumbs.get("thumbnails"), list) else None
        thumbnail_url, thumb_w, thumb_h = _pick_thumbnail_meta(thumb_list_fb)
    # Data de publicação (ex: "5 days ago", "há 2 semanas")
    pub_obj = vr.get("publishedTimeText") or {}
    published_time_text: str | None = None
    if isinstance(pub_obj.get("simpleText"), str):
        published_time_text = pub_obj["simpleText"].strip() or None
    if not published_time_text:
        for run in (pub_obj.get("runs") or [])[:1]:
            published_time_text = (run.get("text") or "").strip() or None
            break
    return {
        "video_id": video_id,
        "title": title or None,
        "view_count_text": view_count_text or None,
        "channel_title": channel_title or None,
        "channel_id": channel_id,
        "thumbnail_url": thumbnail_url,
        "thumbnail_width": thumb_w,
        "thumbnail_height": thumb_h,
        "thumbnail_vertical": thumbnail_is_vertical(thumb_w, thumb_h),
        "scraper_short_view_count": bool(vr.get("shortViewCount")),
        "duration_seconds": secs,
        "video_format": video_format,
        "is_short": video_format == "short",
        "published_time_text": published_time_text,
    }


def _dig_continuation_token(obj: Any) -> str | None:
    """Extrai o token de continuação de um continuationItemRenderer."""
    if isinstance(obj, dict):
        if "continuationItemRenderer" in obj:
            ep = obj["continuationItemRenderer"].get("continuationEndpoint") or {}
            cmd = ep.get("continuationCommand") or {}
            token = (cmd.get("token") or "").strip()
            return token if token else None
        for v in obj.values():
            found = _dig_continuation_token(v)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _dig_continuation_token(item)
            if found:
                return found
    return None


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


def _fetch_continuation_page(
    api_key: str,
    token: str,
    country: str | None = None,
) -> dict | None:
    """
    Requisição POST ao endpoint youtubei/v1/search com continuation para obter
    mais resultados. O endpoint /next não retorna onResponseReceivedCommands
    para busca; /search com continuation sim.
    """
    headers = {
        "User-Agent": USER_AGENT,
        "Content-Type": "application/json",
    }
    body: dict[str, Any] = {
        "context": {
            "client": {
                "clientName": "WEB",
                "clientVersion": "2.20241219.09.00",
            }
        },
        "continuation": token,
    }
    if country and len(country) >= 2:
        body["context"]["client"]["gl"] = str(country).upper()[:2]
    try:
        resp = requests.post(
            f"{YOUTUBEI_SEARCH_URL}?key={api_key}",
            json=body,
            headers=headers,
            timeout=20,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


def _extract_continuation_items(data: dict) -> list[Any]:
    """
    Extrai os itens de uma resposta de continuação.
    Estrutura: onResponseReceivedCommands[0].appendContinuationItemsAction.continuationItems
    """
    commands = data.get("onResponseReceivedCommands") or []
    for cmd in commands:
        action = cmd.get("appendContinuationItemsAction") or {}
        items = action.get("continuationItems") or []
        if items:
            return items
    return []


def build_search_sp(sort_by: str | None = None, date_range: str | None = None) -> str | None:
    """
    Gera o parâmetro 'sp' para a busca do YouTube combinando sort_by e date_range.
    Baseado nos valores protobuf conhecidos do YouTube.
    sort_by: 'relevance' | 'upload_date' | 'views' | 'rating'
    date_range: 'last_hour' | 'today' | 'this_week' | 'this_month' | 'this_year'
        | 'three_months' | 'six_months' (mapeados para o bucket de data do HTML mais próximo)
    """
    import base64

    dr_in = date_range or ''
    if dr_in in ('three_months', 'six_months'):
        date_range = 'this_year'

    sort_map = {
        'relevance': 0,
        'rating': 1,
        'upload_date': 2,
        'views': 3,
    }
    date_map = {
        'last_hour': 1,
        'today': 2,
        'this_week': 3,
        'this_month': 4,
        'this_year': 5,
    }
    sort_val = sort_map.get(sort_by or 'relevance', 0)
    date_val = date_map.get(date_range or '', 0)

    if sort_val == 0 and date_val == 0:
        return None  # sem filtros → sem sp

    buf = bytearray()
    if sort_val > 0:
        # field 1, wire type 0 (varint)
        buf += b'\x08' + bytes([sort_val])
    if date_val > 0:
        if sort_val > 0:
            # sub-message com date + sentinel: \x12\x04\x08{date}\x10\x01
            buf += b'\x12\x04' + bytes([0x08, date_val, 0x10, 0x01])
        else:
            # somente date: \x12\x02\x08{date}
            buf += b'\x12\x02' + bytes([0x08, date_val])
    else:
        if sort_val > 0:
            # somente sort: \x12\x02\x10\x01
            buf += b'\x12\x02\x10\x01'

    return base64.b64encode(bytes(buf)).decode()


def scrape_youtube_search_first_page(
    query: str,
    max_videos: int = 50,
    country: str | None = None,
    sp: str | None = None,
) -> tuple[list[dict], str | None, str | None]:
    """
    Raspa apenas a primeira página de busca.
    Retorna (vídeos, next_token, api_key). next_token é None se não houver mais.
    sp: parâmetro de filtro/ordenação do YouTube (calculado via build_search_sp).
    """
    params: dict[str, str] = {"search_query": query}
    if country and len(country) >= 2:
        params["gl"] = str(country).upper()[:2]
    if sp:
        params["sp"] = sp
    headers = {"User-Agent": USER_AGENT}
    resp = requests.get(SEARCH_URL, params=params, headers=headers, timeout=20)
    resp.raise_for_status()
    html = resp.text
    data = _extract_yt_initial_data(html)
    if not data:
        return [], None, None
    out: list[dict] = []
    seen_ids: set[str] = set()
    _dig_video_renderers(data, out, seen_ids, max_videos)
    next_token = _dig_continuation_token(data)
    api_key = _extract_innertube_api_key(html)
    return out, next_token, api_key


def _get_innertube_api_key(country: str | None = None) -> str | None:
    """Faz um GET leve na página de busca para extrair a api_key (necessária para continuation)."""
    params: dict[str, str] = {"search_query": "a"}
    if country and len(country) >= 2:
        params["gl"] = str(country).upper()[:2]
    resp = requests.get(SEARCH_URL, params=params, headers={"User-Agent": USER_AGENT}, timeout=15)
    return _extract_innertube_api_key(resp.text)


def scrape_youtube_search_continuation(
    continuation_token: str,
    api_key: str | None = None,
    max_videos: int = 50,
    country: str | None = None,
) -> tuple[list[dict], str | None]:
    """
    Busca a próxima página usando o token de continuação.
    Se api_key não for passada, obtém da página (um GET extra).
    Retorna (vídeos, next_token). next_token é None se não houver mais.
    """
    if not api_key:
        api_key = _get_innertube_api_key(country)
    if not api_key:
        return [], None
    cont_data = _fetch_continuation_page(api_key, continuation_token, country)
    if not cont_data:
        return [], None
    items = _extract_continuation_items(cont_data)
    if not items:
        return [], None
    out: list[dict] = []
    seen_ids: set[str] = set()
    _dig_video_renderers(items, out, seen_ids, max_videos)
    next_token = _dig_continuation_token(items)
    return out, next_token


def scrape_youtube_search(
    query: str,
    max_videos: int = MAX_VIDEOS_DEFAULT,
    country: str | None = None,
) -> list[dict]:
    """
    Raspa a página de busca do YouTube (results?search_query=...) e extrai
    vídeos do JSON embutido (ytInitialData). Usa paginação via continuation token
    para obter mais resultados quando necessário.
    country: código ISO (ex: BR, US) para gl=; resultados tendem ao país.

    Retorna lista de dicts: video_id, title, view_count_text, channel_title, thumbnail_url.
    """
    out, continuation_token, api_key = scrape_youtube_search_first_page(query, max_videos, country)
    if not continuation_token or not api_key:
        return out

    pages_fetched = 0
    while (
        len(out) < max_videos
        and continuation_token
        and pages_fetched < MAX_CONTINUATION_PAGES
    ):
        time.sleep(DELAY_BETWEEN_REQUESTS_SEC)
        more, continuation_token = scrape_youtube_search_continuation(
            continuation_token, api_key, max_videos, country
        )
        if not more:
            break
        seen = {v.get("video_id") for v in out}
        for v in more:
            vid = (v.get("video_id") or "").strip()
            if vid and vid not in seen:
                seen.add(vid)
                out.append(v)
                if len(out) >= max_videos:
                    break
        pages_fetched += 1

    return out


DEFAULT_COUNTRIES = ["BR", "US"]

CHANNEL_URL = "https://www.youtube.com/channel/{channel_id}"
WATCH_URL = "https://www.youtube.com/watch?v={video_id}"


def scrape_video_published_at(video_id: str) -> "datetime | None":
    """Data de publicação via HTML da watch page (sem Data API / sem BYOK de utilizador)."""
    from datetime import datetime

    from app.utils.discovery_published_at import parse_publish_date_from_watch_html

    vid = (video_id or "").strip()
    if not vid:
        return None
    url = WATCH_URL.format(video_id=vid)
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=headers, timeout=12)
            if resp.status_code == 429:
                time.sleep(1.5 * (attempt + 1))
                continue
            if resp.status_code != 200:
                return None
            return parse_publish_date_from_watch_html(resp.text)
        except Exception:
            if attempt < 2:
                time.sleep(0.8 * (attempt + 1))
            continue
    return None


def scrape_video_published_at_batch(
    video_ids: list[str],
    *,
    max_workers: int = 4,
    delay_sec: float = 0.35,
) -> dict[str, "datetime | None"]:
    """Raspa published_at de vários vídeos (poucos workers + pausa — evita HTTP 429 do YouTube)."""
    import time
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from datetime import datetime

    unique = list(dict.fromkeys(v for v in video_ids if (v or "").strip()))
    if not unique:
        return {}
    out: dict[str, datetime | None] = {}
    workers = min(max(1, max_workers), len(unique))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(scrape_video_published_at, vid): vid for vid in unique}
        for future in as_completed(futures):
            vid = futures[future]
            try:
                out[vid] = future.result()
            except Exception:
                out[vid] = None
            if delay_sec > 0:
                time.sleep(delay_sec)
    return out

# Cache TTL para inscritos: evita re-raspar o mesmo canal a cada busca.
# Inscritos raramente mudam em minutos — 2 horas é seguro e elimina ~95% das requests.
_SUB_CACHE_TTL_SEC = 7_200  # 2 horas
_sub_cache: dict[str, tuple[int | None, float]] = {}  # {channel_id: (count, expires_at)}


def scrape_channel_country(channel_id: str) -> str | None:
    """País do canal na página /channel/ (fallback sem Data API)."""
    cid = (channel_id or "").strip()
    if not cid:
        return None
    try:
        resp = requests.get(
            CHANNEL_URL.format(channel_id=cid),
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            timeout=12,
        )
        if resp.status_code != 200:
            return None
        html = resp.text
        for pattern in (
            r'"countryCode"\s*:\s*"([A-Z]{2})"',
            r'"country"\s*:\s*"([A-Z]{2})"',
        ):
            m = re.search(pattern, html)
            if m:
                return m.group(1).upper()
    except Exception:
        return None
    return None


def scrape_channel_countries_batch(
    channel_ids: list[str],
    *,
    max_workers: int = 6,
) -> dict[str, str | None]:
    """Raspa país do canal em paralelo (sem quota Data API)."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    unique = list(dict.fromkeys(c for c in channel_ids if (c or "").strip()))
    if not unique:
        return {}
    out: dict[str, str | None] = {}
    workers = min(max(1, max_workers), len(unique))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(scrape_channel_country, cid): cid for cid in unique}
        for future in as_completed(futures):
            cid = futures[future]
            try:
                out[cid] = future.result()
            except Exception:
                out[cid] = None
    return out


def clear_subscriber_scrape_memory_cache() -> None:
    """Invalida cache in-process (ex.: após corrigir parser ou refresh forçado)."""
    _sub_cache.clear()


def _parse_subscriber_count_text(text: str) -> int | None:
    """
    Converte texto de inscritos do YouTube para inteiro.
    Suporta PT-BR ("361 mil", "19,9 mi de", "1,2 bi de") e EN ("512K", "1.2M").
    IMPORTANTE: "mil" = 1.000, "mi" = 1.000.000 — não confundir "m" de "mi" com "M" de million.
    """
    import re as _re

    # Normaliza espaços: \xa0 (non-breaking space) que o YouTube usa vira espaço normal
    text = text.replace("\xa0", " ").lower().strip()
    for word in ("de inscritos", "inscritos", "de subscribers", "subscribers", "subscriber", "inscrito",
                 "milhões de", "milhão de", "million"):
        text = text.replace(word, "").strip()
    text = text.strip()

    # Sufixos PT-BR e EN, ordem importa: "mil" antes de "mi" antes de "m"
    suffix_map = {
        "mil": 1_000,
        "bi":  1_000_000_000,
        "mi":  1_000_000,
        "k":   1_000,
        "m":   1_000_000,
        "b":   1_000_000_000,
    }
    suffix_pattern = "|".join(suffix_map.keys())
    m = _re.match(rf"([\d,\.]+)\s*({suffix_pattern})?", text)
    if not m:
        return None

    num_str = m.group(1)
    suffix = (m.group(2) or "").lower()

    # PT-BR usa vírgula como separador decimal (ex: "19,9") e ponto como milhar (ex: "1.200")
    # Se tem vírgula → é decimal PT-BR: substituir por ponto
    if "," in num_str:
        num_str = num_str.replace(".", "").replace(",", ".")
    else:
        # Sem vírgula: ponto é separador de milhar BR → remover (ex: "1.200" → "1200")
        # Exceto se for decimal EN com apenas 1 ponto e ≤2 dígitos após (ex: "1.2")
        parts = num_str.split(".")
        if len(parts) == 2 and len(parts[1]) <= 2:
            pass  # decimal EN: manter como está
        else:
            num_str = num_str.replace(".", "")

    try:
        num = float(num_str)
    except ValueError:
        return None

    mult = suffix_map.get(suffix, 1)
    return round(num * mult)


def _sub_count_from_renderer_block(block: str) -> int | None:
    """Dentro de um bloco JSON (owner/metadata): número exato antes de texto abreviado."""
    numeric = re.search(r'"subscriberCount"\s*:\s*"(\d+)"', block)
    if numeric:
        try:
            return int(numeric.group(1))
        except ValueError:
            pass
    runs = re.search(
        r'"subscriberCountText"[\s\S]{0,500}?"runs"\s*:\s*\[[\s\S]{0,250}?"text"\s*:\s*"([^"]+)"',
        block,
    )
    if runs:
        n = _parse_subscriber_count_text(runs.group(1))
        if n is not None:
            return n
    simple = re.search(
        r'"subscriberCountText"[\s\S]{0,500}?"simpleText"\s*:\s*"([^"]+)"',
        block,
    )
    if simple:
        return _parse_subscriber_count_text(simple.group(1))
    return None


def _channel_id_from_video_details(html: str) -> str | None:
    m = re.search(
        r'"videoDetails"\s*:\s*\{[\s\S]{0,5000}?"channelId"\s*:\s*"(UC[^"]+)"',
        html,
    )
    return m.group(1) if m else None


def _extract_sub_count_from_watch_html(html: str, channel_id: str | None = None) -> int | None:
    """
    Inscritos do canal dono do vídeo na watch page.
    Não usa o primeiro subscriberCountText da página (sidebar/recomendados).
    """
    cid = (channel_id or "").strip() or _channel_id_from_video_details(html)
    vd_pos = html.find('"videoDetails"')
    scope = html[vd_pos:] if vd_pos >= 0 else html

    for anchor, _ in (
        (r'"videoOwnerRenderer"\s*:\s*\{', False),
        (r'"playerMicroformatRenderer"\s*:\s*\{', False),
    ):
        m = re.search(anchor, scope if cid else html)
        if not m:
            continue
        chunk = (scope if cid else html)[m.start() : m.start() + 12_000]
        n = _sub_count_from_renderer_block(chunk)
        if n is not None:
            return n

    if not cid:
        return None

    esc = re.escape(cid)

    # Microformat / owner com externalChannelId = dono (contador numérico exato)
    for pattern in (
        rf'"externalChannelId"\s*:\s*"{esc}"[\s\S]{{0,3000}}?"subscriberCount"\s*:\s*"(\d+)"',
        rf'"channelId"\s*:\s*"{esc}"[\s\S]{{0,3000}}?"subscriberCount"\s*:\s*"(\d+)"',
    ):
        m = re.search(pattern, scope)
        if m:
            try:
                return int(m.group(1))
            except ValueError:
                pass

    for pattern in (
        rf'"channelId"\s*:\s*"{esc}"[\s\S]{{0,3500}}?"subscriberCount"\s*:\s*"(\d+)"',
        rf'"{esc}"[\s\S]{{0,3500}}?"subscriberCount"\s*:\s*"(\d+)"',
    ):
        m = re.search(pattern, scope)
        if m:
            try:
                return int(m.group(1))
            except ValueError:
                pass

    for pattern in (
        rf'"channelId"\s*:\s*"{esc}"[\s\S]{{0,3500}}?"subscriberCountText"[\s\S]{{0,500}}?"runs"\s*:\s*\[[\s\S]{{0,250}}?"text"\s*:\s*"([^"]+)"',
        rf'"channelId"\s*:\s*"{esc}"[\s\S]{{0,3500}}?"subscriberCountText"[\s\S]{{0,500}}?"simpleText"\s*:\s*"([^"]+)"',
    ):
        m = re.search(pattern, scope)
        if m:
            n = _parse_subscriber_count_text(m.group(1))
            if n is not None:
                return n

    return None


def _extract_sub_count_from_channel_html(html: str) -> int | None:
    """Inscritos na página /channel/ — metadata do canal, não vídeos sugeridos."""
    for anchor in (
        r'"channelMetadataRenderer"\s*:\s*\{',
        r'"c4TabbedHeaderRenderer"\s*:\s*\{',
        r'"channelHeaderRenderer"\s*:\s*\{',
    ):
        m = re.search(anchor, html)
        if m:
            chunk = html[m.start() : m.start() + 6000]
            n = _sub_count_from_renderer_block(chunk)
            if n is not None:
                return n
    return None


def _extract_sub_count_from_html(html: str) -> int | None:
    """Compat: tenta watch (owner) e depois channel layout."""
    n = _extract_sub_count_from_watch_html(html)
    if n is not None:
        return n
    return _extract_sub_count_from_channel_html(html)


def _scrape_subs_for_channel(
    channel_id: str,
    video_id: str | None,
    *,
    bypass_memory_cache: bool = False,
) -> int | None:
    """
    Obtém inscritos do canal priorizando a watch page do vídeo (número preciso,
    ex: "2,03 mi") com fallback na página do canal.
    Usa cache TTL de 2 horas — canais já vistos não geram request.
    """
    import time as _time

    if not bypass_memory_cache:
        cached = _sub_cache.get(channel_id)
        if cached is not None:
            count, expires_at = cached
            if _time.monotonic() < expires_at:
                return count

    result: int | None = None
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.9"}

    # 1) watch page — número exato como aparece na interface do vídeo
    if video_id:
        url = WATCH_URL.format(video_id=video_id)
        for attempt in range(3):
            try:
                resp = requests.get(url, headers=headers, timeout=12)
                if resp.status_code == 429:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                if resp.status_code != 200:
                    break
                result = _extract_sub_count_from_watch_html(resp.text, channel_id=channel_id)
                break
            except Exception:
                if attempt < 2:
                    time.sleep(0.8 * (attempt + 1))

    # 2) fallback: página do canal
    if result is None:
        ch_url = CHANNEL_URL.format(channel_id=channel_id)
        for attempt in range(3):
            try:
                resp = requests.get(ch_url, headers=headers, timeout=12)
                if resp.status_code == 429:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                if resp.status_code != 200:
                    break
                result = _extract_sub_count_from_channel_html(resp.text)
                break
            except Exception:
                if attempt < 2:
                    time.sleep(0.8 * (attempt + 1))

    if not bypass_memory_cache:
        _sub_cache[channel_id] = (result, _time.monotonic() + _SUB_CACHE_TTL_SEC)
    return result


def scrape_channel_subscriber_counts(
    channel_video_map: dict[str, str | None],
    max_workers: int = 16,
    *,
    bypass_memory_cache: bool = False,
) -> dict[str, int | None]:
    """
    Raspa inscritos de múltiplos canais em paralelo (sem API, sem cota).
    channel_video_map: {channel_id: video_id} — video_id usado para watch page (precisa).
    Canais já no cache retornam instantaneamente sem request HTTP.
    Retorna dict {channel_id: subscriber_count}.
    """
    import time as _time
    from concurrent.futures import ThreadPoolExecutor, as_completed

    unique = {cid: vid for cid, vid in channel_video_map.items() if cid}
    if not unique:
        return {}

    results: dict[str, int | None] = {}

    # Separa canais já em cache (resposta imediata) dos que precisam de request
    now = _time.monotonic()
    to_fetch: dict[str, str | None] = dict(unique)
    if not bypass_memory_cache:
        to_fetch = {}
        for cid, vid in unique.items():
            cached = _sub_cache.get(cid)
            if cached is not None and now < cached[1]:
                results[cid] = cached[0]
            else:
                to_fetch[cid] = vid

    if not to_fetch:
        return results

    workers = min(max_workers, len(to_fetch))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_to_id = {
            executor.submit(
                _scrape_subs_for_channel, cid, vid, bypass_memory_cache=bypass_memory_cache
            ): cid
            for cid, vid in to_fetch.items()
        }
        for future in as_completed(future_to_id):
            cid = future_to_id[future]
            try:
                results[cid] = future.result()
            except Exception:
                results[cid] = None
    return results


def run_youtube_trending_scrape(
    db: "Session",
    country_codes: list[str] | None = None,
    user_id: str | None = None,
    auto_ingest_outliers: bool = True,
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

    if auto_ingest_outliers and user_id:
        try:
            from app.services.outlier_auto_ingest_service import OutlierAutoIngestService

            ingestor = OutlierAutoIngestService(db, user_id=user_id)
            # Ingestão leve por execução para não travar o scraper.
            ingestor.ingest_from_recent_scraped(limit=3)
        except Exception:
            # Não falha o scraping por causa da ingestão automática.
            pass

    return total
