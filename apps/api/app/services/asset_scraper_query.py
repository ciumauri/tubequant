"""Normalização de *queries* do asset scraper (dedupe e compatibilidade com listagens)."""
from __future__ import annotations

import re

_MAX_NORM_LEN = 480


def normalize_asset_scraper_query(q: str) -> str:
    """
    Colapsa espaços, minúsculas, remove aspas tipográficas; trunca a um teto.
    Diferente de _sanitize_stock_api_query (APIs): aqui a chave de cache é estável.
    """
    s = re.sub(r"\s+", " ", (q or "").strip()).lower()
    for ch in ("\u2018", "\u2019", "\u201c", "\u201d", "\u00ab", "\u00bb"):
        s = s.replace(ch, " ")
    s = re.sub(r"['\"`]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" ,.")
    if len(s) > _MAX_NORM_LEN:
        s = s[:_MAX_NORM_LEN].rstrip()
    return s
