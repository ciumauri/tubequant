"""
Scraper público do Pikwizard:

- Listagem: tenta usar páginas server-rendered do tipo ``/s/video/<slug>/``.
  A listagem normalmente inclui um script JSON-LD (ItemList) com URLs de itens.
- Item: a página do vídeo expõe ``url_video_preview`` (MP4) no payload JSON (Next.js).

Nota: como é scraping, o markup pode mudar. O objetivo aqui é ter um parser robusto
o suficiente para o payload JSON/JSON-LD, com rotação por ``listing_pick_offset``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import dataclass
from typing import Any, ClassVar
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.services.stock_clip_aspect import clip_dimensions_match_orientation

logger = logging.getLogger(__name__)

_MAX_PIKWIZARD_ITEMS_ORIENTATION_SCAN = 12

_BASE: ClassVar[str] = "https://pikwizard.com"

_JSON_LD_SCRIPT_RE = re.compile(
    r"""<script[^>]+type=["']application/ld\+json["'][^>]*>(?P<body>[\s\S]*?)</script>""",
    re.IGNORECASE,
)

_ITEM_URL_RE = re.compile(
    r"https://pikwizard\.com/video/[^\"'\s<>]+?/[a-f0-9]{32}/",
    re.IGNORECASE,
)

# Pode aparecer "url_video_preview":"..." em JSON normal, ou \"url_video_preview\":\"...\"
# dentro de strings empurradas pelo runtime do Next.js.
_URL_VIDEO_PREVIEW_RE = re.compile(
    r'(?:\\?"url_video_preview\\?")\s*:\s*(?:\\?")(?P<url>https?://.*?\.mp4.*?)(?:\\?")',
    re.IGNORECASE,
)


@dataclass(frozen=True)
class PikwizardScrapeResult:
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


def _slugify_query_for_path(normalized_query: str) -> str:
    # Mantém compatível com a normalização que já transforma para tokens simples.
    # O Pikwizard usa hífen na rota "/s/video/<slug>/".
    s = (normalized_query or "").strip().lower()
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"[^a-z0-9-]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s or "video"


def _pikwizard_listing_url_for_query(normalized_query: str) -> str:
    slug = _slugify_query_for_path(normalized_query)
    return f"{_BASE}/s/video/{quote(slug, safe='-')}/"


def _listing_pick_index(normalized_query: str, listing_pick_offset: int) -> int:
    digest = hashlib.md5(normalized_query.encode("utf-8")).hexdigest()
    base = int(digest[:10], 16)
    return base + int(listing_pick_offset)


def _all_item_urls_from_listing(html: str) -> list[str]:
    """
    Extrai URLs de itens preferindo JSON-LD (ItemList), mas com fallback via regex.
    """
    out: list[str] = []
    seen: set[str] = set()

    for m in _JSON_LD_SCRIPT_RE.finditer(html or ""):
        raw = (m.group("body") or "").strip()
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except Exception:
            continue

        # JSON-LD pode ser dict ou list; interessam objetos com itemListElement[*].url
        candidates: list[Any] = payload if isinstance(payload, list) else [payload]
        for obj in candidates:
            if not isinstance(obj, dict):
                continue
            items = obj.get("itemListElement")
            if not isinstance(items, list):
                continue
            for it in items:
                if not isinstance(it, dict):
                    continue
                u = it.get("url")
                if not isinstance(u, str):
                    continue
                u = u.strip()
                if not u.startswith(f"{_BASE}/video/"):
                    continue
                if not u.endswith("/"):
                    u += "/"
                if u not in seen:
                    seen.add(u)
                    out.append(u)

    # Fallback: regex no HTML inteiro
    for m2 in _ITEM_URL_RE.finditer(html or ""):
        u = (m2.group(0) or "").strip()
        if not u.endswith("/"):
            u += "/"
        if u not in seen:
            seen.add(u)
            out.append(u)

    return out


def _pick_item_url_from_listing(
    html: str,
    *,
    normalized_query: str,
    listing_pick_offset: int,
) -> str | None:
    urls = _all_item_urls_from_listing(html)
    if not urls:
        return None
    idx = _listing_pick_index(normalized_query, listing_pick_offset) % len(urls)
    return urls[idx]


def _video_dimensions_from_pikwizard_item_html(html: str) -> tuple[int, int] | None:
    """Extrai pares width/height do JSON embutido (best-effort)."""
    if not html:
        return None
    for m in re.finditer(r'"width"\s*:\s*(\d+)\s*,\s*"height"\s*:\s*(\d+)', html):
        w, h = int(m.group(1)), int(m.group(2))
        if w >= 120 and h >= 120:
            return w, h
    for m in re.finditer(r'"height"\s*:\s*(\d+)\s*,\s*"width"\s*:\s*(\d+)', html):
        h, w = int(m.group(1)), int(m.group(2))
        if w >= 120 and h >= 120:
            return w, h
    return None


def _ordered_pikwizard_item_urls(
    html: str,
    *,
    normalized_query: str,
    listing_pick_offset: int,
) -> list[str]:
    urls = _all_item_urls_from_listing(html)
    if not urls:
        return []
    idx = _listing_pick_index(normalized_query, listing_pick_offset) % len(urls)
    return urls[idx:] + urls[:idx]


def _mp4_url_from_item_page(html: str) -> str | None:
    """
    Extrai ``url_video_preview`` do payload JSON embutido (Next.js).
    """
    m = _URL_VIDEO_PREVIEW_RE.search(html or "")
    if not m:
        return None
    u = (m.group("url") or "").strip()
    if not u:
        return None
    # O JSON vem com escapes tipo \u0026. json.loads ajuda.
    try:
        u2 = json.loads(f'"{u}"')
        if isinstance(u2, str) and u2.strip():
            return u2.strip()
    except Exception:
        pass
    return u


def scrape_pikwizard_first_mp4(
    normalized_query: str,
    *,
    listing_pick_offset: int = 0,
    clip_orientation: str | None = None,
) -> PikwizardScrapeResult:
    want = (clip_orientation or "").strip().lower()
    listing = _pikwizard_listing_url_for_query(normalized_query)
    with _http_client() as client:
        lr = client.get(listing)
        lr.raise_for_status()
        listing_html = lr.text
        if want not in ("landscape", "portrait"):
            item_url = _pick_item_url_from_listing(
                listing_html,
                normalized_query=normalized_query,
                listing_pick_offset=listing_pick_offset,
            )
            if not item_url:
                raise RuntimeError("Nenhum item encontrado na listagem do Pikwizard")

            ir = client.get(item_url)
            ir.raise_for_status()
            mp4 = _mp4_url_from_item_page(ir.text)
            if not mp4:
                raise RuntimeError("Nenhum url_video_preview (.mp4) encontrado no item do Pikwizard")

            logger.info("Pikwizard scrape ok listing=%s item=%s", listing, item_url)

            return PikwizardScrapeResult(
                public_url=mp4,
                item_page_url=item_url,
                listing_url=listing,
            )

        ordered = _ordered_pikwizard_item_urls(
            listing_html,
            normalized_query=normalized_query,
            listing_pick_offset=listing_pick_offset,
        )
        if not ordered:
            raise RuntimeError("Nenhum item encontrado na listagem do Pikwizard")
        last_item: str | None = None
        fallback_mp4: str | None = None
        fallback_item: str | None = None
        for item_url in ordered[:_MAX_PIKWIZARD_ITEMS_ORIENTATION_SCAN]:
            last_item = item_url
            ir = client.get(item_url)
            ir.raise_for_status()
            body = ir.text
            mp4 = _mp4_url_from_item_page(body)
            if not mp4:
                continue
            if fallback_mp4 is None:
                fallback_mp4, fallback_item = mp4, item_url
            dims = _video_dimensions_from_pikwizard_item_html(body)
            if dims is None:
                continue
            w, h = dims
            if clip_dimensions_match_orientation(w, h, want):
                logger.info(
                    "Pikwizard scrape ok listing=%s item=%s dims=%sx%s want=%s",
                    listing,
                    item_url,
                    w,
                    h,
                    want,
                )
                return PikwizardScrapeResult(
                    public_url=mp4,
                    item_page_url=item_url,
                    listing_url=listing,
                )
        if fallback_mp4 and fallback_item:
            logger.warning(
                "Pikwizard: sem dimensões compatíveis com %r; a usar primeiro preview encontrado item=%s",
                want,
                fallback_item,
            )
            return PikwizardScrapeResult(
                public_url=fallback_mp4,
                item_page_url=fallback_item,
                listing_url=listing,
            )
        raise RuntimeError(
            "Nenhum url_video_preview (.mp4) no Pikwizard após "
            f"{min(len(ordered), _MAX_PIKWIZARD_ITEMS_ORIENTATION_SCAN)} itens (último: {last_item!r})"
        )

