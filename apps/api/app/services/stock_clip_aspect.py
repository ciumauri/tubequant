"""Orientação alvo dos clipes de stock (API + scraper) — alinhada ao canvas ou forçada."""

from __future__ import annotations

import os
from typing import Any, Literal

StockClipAspectMode = Literal["match_output", "landscape", "portrait"]


def parse_stock_clip_aspect_mode(value: Any) -> StockClipAspectMode:
    t = str(value or "").strip().lower()
    if t in ("landscape", "landscape_16_9", "16_9", "16:9", "horizontal"):
        return "landscape"
    if t in ("portrait", "portrait_9_16", "9_16", "9:16", "vertical"):
        return "portrait"
    return "match_output"


def stock_clip_aspect_mode_from_env() -> StockClipAspectMode | None:
    """Se ``STOCK_BROLL_CLIP_ASPECT`` estiver definido e for válido, devolve o modo; senão None (usa default BD)."""
    raw = (os.getenv("STOCK_BROLL_CLIP_ASPECT") or "").strip().lower()
    if not raw:
        return None
    if raw in ("match_output", "match", "canvas", "auto"):
        return "match_output"
    if raw in ("landscape", "landscape_16_9", "16_9", "16:9", "horizontal"):
        return "landscape"
    if raw in ("portrait", "portrait_9_16", "9_16", "9:16", "vertical"):
        return "portrait"
    return None


def effective_stock_clip_search(
    mode: StockClipAspectMode,
    canvas_orientation: str,
    min_width: int,
    min_height: int,
) -> tuple[str, int, int]:
    """
    Devolve ``(orientation, min_width, min_height)`` para pesquisas nas APIs e filtro nos scrapers.

    * ``match_output``: usa a orientação derivada da resolução do render e os mínimos passados pelo caller.
    * ``landscape`` / ``portrait``: força o modo (16:9 típico vs 9:16) com limiares HD estáveis nas APIs.
    """
    co = (canvas_orientation or "landscape").strip().lower()
    if co not in ("landscape", "portrait"):
        co = "landscape"
    if mode == "landscape":
        return "landscape", 1280, 720
    if mode == "portrait":
        return "portrait", 720, 1280
    return co, max(1, int(min_width)), max(1, int(min_height))


def clip_dimensions_match_orientation(width: int, height: int, want: str) -> bool:
    """``want``: ``landscape`` (w >= h) ou ``portrait`` (h > w), alinhado aos filtros das APIs internas."""
    w = int(width)
    h = int(height)
    if w < 1 or h < 1:
        return False
    o = (want or "").strip().lower()
    if o == "landscape":
        return w >= h
    if o == "portrait":
        return h > w
    return True
