"""
Resolve o primeiro clipe .mp4 público no Mixkit via HTML (listagem + página do item).
Não depende de Playwright na *happy path*; usa httpx. Sujeito a alterações de markup do site
(listagens com ``href`` relativos vs absolutos, etc.).
"""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from typing import ClassVar
from urllib.parse import quote

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

# Slugs de categoria vistos em mixkit.co/free-stock-video/…
_MIXKIT_CATEGORY_SLUGS: ClassVar[set[str]] = frozenset(  # type: ignore[assignment]
    {
        "nature",
        "ocean",
        "animal",
        "funny",
        "romantic",
        "ai-generated",
        "discover",
    }
)

# Listagem: o site passou a usar sobretudo `href="/free-stock-video/slug-123/"` (relativo).
# Mantém-se também o padrão antigo com URL absoluta.
_ITEM_PATH_RE = re.compile(
    r"https://mixkit\.co/free-stock-video/[^\"'\s<>]+?-(\d+)/"
)
_HREF_REL_ITEM_RE = re.compile(
    r"""href=['"](/free-stock-video/[^'"#?>\s]+?-\d+/?)['"]""",
    re.IGNORECASE,
)
# Vídeo no player da página de item
_MP4_RE = re.compile(
    r'src="(https://assets\.mixkit\.co/videos/\d+/\d+-\d+\.mp4)"'
)


@dataclass(frozen=True)
class MixkitScrapeResult:
    public_url: str
    item_page_url: str
    listing_url: str


def _http_client() -> httpx.Client:
    timeout = float(settings.asset_scraper_http_timeout_seconds or 30.0)
    headers = {
        "User-Agent": (settings.asset_scraper_user_agent or "").strip()
        or "TubeQuant-AssetScraper/1.0",
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }
    return httpx.Client(
        timeout=httpx.Timeout(timeout, connect=min(30.0, timeout)),
        headers=headers,
        follow_redirects=True,
    )


def _mixkit_listing_url_for_query(normalized_query: str) -> str:
    """Escolhe uma listagem: categoria conhecida ou a grelha geral de stock."""
    for token in re.split(r"[\s,;]+", normalized_query):
        t = (token or "").strip().lower()
        if t and t in _MIXKIT_CATEGORY_SLUGS:
            return f"https://mixkit.co/free-stock-video/{quote(t, safe='')}/"
    return "https://mixkit.co/free-stock-video/"


def _normalize_item_href_path(path: str) -> str:
    p = (path or "").strip()
    if not p.startswith("/"):
        p = "/" + p
    if not p.endswith("/"):
        p = p + "/"
    return p


def _all_item_urls_from_listing(html: str) -> list[str]:
    """Todos os links de item na listagem, ordem do HTML, sem duplicados."""
    out: list[str] = []
    seen: set[str] = set()
    for m in _HREF_REL_ITEM_RE.finditer(html):
        path = _normalize_item_href_path(m.group(1) or "")
        if not path.startswith("/free-stock-video/"):
            continue
        full = f"https://mixkit.co{path}"
        if full not in seen:
            seen.add(full)
            out.append(full)
    for m2 in _ITEM_PATH_RE.finditer(html):
        u = m2.group(0).rstrip(")'\"")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _listing_pick_index(normalized_query: str, listing_pick_offset: int) -> int:
    """Índice estável por query + deslocamento por cena (evita sempre o 1.º clipe da grelha)."""
    digest = hashlib.md5(normalized_query.encode("utf-8")).hexdigest()
    base = int(digest[:10], 16)
    return base + int(listing_pick_offset)


def _pick_item_url_from_listing(html: str, *, normalized_query: str, listing_pick_offset: int) -> str | None:
    urls = _all_item_urls_from_listing(html)
    if not urls:
        return None
    idx = _listing_pick_index(normalized_query, listing_pick_offset) % len(urls)
    return urls[idx]


def _mp4_url_from_item_page(html: str) -> str | None:
    m = _MP4_RE.search(html)
    if m:
        return m.group(1)
    return None


def scrape_mixkit_first_mp4(
    normalized_query: str,
    *,
    listing_pick_offset: int = 0,
) -> MixkitScrapeResult:
    """
    Obtém URL pública de um ficheiro .mp4 (CDN Mixkit) a partir de uma *query* já normalizada.

    A listagem geral não é pesquisa semântica: escolhe-se um item da grelha com índice
    ``(hash(query) + listing_pick_offset) % N`` para não repetir sempre o mesmo clipe.
    """
    listing = _mixkit_listing_url_for_query(normalized_query)
    with _http_client() as client:
        lr = client.get(listing)
        lr.raise_for_status()
        item_url = _pick_item_url_from_listing(
            lr.text,
            normalized_query=normalized_query,
            listing_pick_offset=listing_pick_offset,
        )
        if not item_url:
            raise RuntimeError("Nenhum link de item de vídeo encontrado na listagem Mixkit")
        ir = client.get(item_url)
        ir.raise_for_status()
        mp4 = _mp4_url_from_item_page(ir.text)
        if not mp4:
            raise RuntimeError("Nenhum src de vídeo .mp4 encontrado na página do item Mixkit")
        logger.info("Mixkit scrape ok listing=%s item=%s", listing, item_url)
    return MixkitScrapeResult(
        public_url=mp4,
        item_page_url=item_url,
        listing_url=listing,
    )
