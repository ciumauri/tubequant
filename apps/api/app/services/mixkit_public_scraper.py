"""
Resolve o primeiro clipe .mp4 público no Mixkit via HTML (listagem + página do item).
Não depende de Playwright na *happy path*; usa httpx. Sujeito a alterações de markup do site
(listagens com ``href`` relativos vs absolutos, etc.).
"""
from __future__ import annotations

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


def _first_item_url_from_listing(html: str) -> str | None:
    m = _HREF_REL_ITEM_RE.search(html)
    if m:
        path = (m.group(1) or "").strip()
        if not path.startswith("/"):
            path = "/" + path
        if not path.endswith("/"):
            path = path + "/"
        return f"https://mixkit.co{path}"
    for m2 in _ITEM_PATH_RE.finditer(html):
        return m2.group(0).rstrip(")'\"")
    return None


def _mp4_url_from_item_page(html: str) -> str | None:
    m = _MP4_RE.search(html)
    if m:
        return m.group(1)
    return None


def scrape_mixkit_first_mp4(normalized_query: str) -> MixkitScrapeResult:
    """
    Obtém URL pública de um ficheiro .mp4 (CDN Mixkit) a partir de uma *query* já normalizada.
    """
    listing = _mixkit_listing_url_for_query(normalized_query)
    with _http_client() as client:
        lr = client.get(listing)
        lr.raise_for_status()
        item_url = _first_item_url_from_listing(lr.text)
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
