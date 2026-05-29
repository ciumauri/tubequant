"""Idioma de conteúdo no índice discovery (YouTube API + heurística de título)."""

from __future__ import annotations

import re
from typing import Any

# Códigos do filtro UI (ISO 639-1)
_SUPPORTED = frozenset({"en", "es", "ja", "ru", "ar", "id", "ko", "bn", "pt"})

_ALIASES: dict[str, str] = {
    "pt-br": "pt",
    "pt-pt": "pt",
    "en-us": "en",
    "en-gb": "en",
    "es-es": "es",
    "es-419": "es",
    "es-mx": "es",
    "ja-jp": "ja",
    "ru-ru": "ru",
    "ar-sa": "ar",
    "id-id": "id",
    "in": "id",
    "ko-kr": "ko",
    "bn-bd": "bn",
    "bn-in": "bn",
}

_COUNTRY_LANG: dict[str, str] = {
    "BR": "pt",
    "PT": "pt",
    "ES": "es",
    "MX": "es",
    "AR": "es",
    "CO": "es",
    "CL": "es",
    "PE": "es",
    "VE": "es",
    "US": "en",
    "GB": "en",
    "CA": "en",
    "AU": "en",
    "NZ": "en",
    "IE": "en",
    "JP": "ja",
    "RU": "ru",
    "BY": "ru",
    "KZ": "ru",
    "SA": "ar",
    "AE": "ar",
    "EG": "ar",
    "IQ": "ar",
    "ID": "id",
    "KR": "ko",
    "BD": "bn",
}

_RE_ARABIC = re.compile(r"[\u0600-\u06FF]")
_RE_CYRILLIC = re.compile(r"[\u0400-\u04FF]")
_RE_HIRAGANA_KATAKANA = re.compile(r"[\u3040-\u30FF]")
_RE_HANGUL = re.compile(r"[\uAC00-\uD7AF]")
_RE_BENGALI = re.compile(r"[\u0980-\u09FF]")
_RE_LATIN = re.compile(r"[A-Za-zÀ-ÿ]+", re.UNICODE)

_PT_MARKERS = re.compile(
    r"\b(não|nao|você|voce|como|para|mais|esse|esta|isso|também|tambem|porque|quando|muito|sobre|vocês)\b",
    re.I,
)
_ES_MARKERS = re.compile(
    r"\b(qué|que|cómo|como|más|mas|está|esta|también|tambien|porque|muy|desde|todo|para|con|donde)\b",
    re.I,
)
_EN_MARKERS = re.compile(
    r"\b(the|and|you|this|what|how|with|your|from|that|have|about|why|when|best)\b",
    re.I,
)
_ID_MARKERS = re.compile(
    r"\b(yang|dan|untuk|dengan|ini|tidak|adalah|dari|akan|atau|pada)\b",
    re.I,
)
_PT_CHARS = re.compile(r"[ãõç]", re.I)
_ES_CHARS = re.compile(r"[ñ¿¡]", re.I)


def normalize_content_language(raw: str | None) -> str | None:
    """Normaliza BCP-47 / YouTube para código base (ex.: pt-BR → pt)."""
    if not raw or not str(raw).strip():
        return None
    s = str(raw).strip().lower().replace("_", "-")
    if s in _ALIASES:
        return _ALIASES[s]
    if s in _SUPPORTED:
        return s
    base = s.split("-")[0]
    if base in _SUPPORTED:
        return base
    return None


def detect_language_from_title(title: str | None) -> str | None:
    """Heurística por escrita e palavras frequentes (sem dependência externa)."""
    if not title or not str(title).strip():
        return None
    t = str(title).strip()

    if _RE_BENGALI.search(t):
        return "bn"
    if _RE_ARABIC.search(t):
        return "ar"
    if _RE_CYRILLIC.search(t):
        return "ru"
    if _RE_HIRAGANA_KATAKANA.search(t):
        return "ja"
    if _RE_HANGUL.search(t):
        return "ko"

    if not _RE_LATIN.search(t):
        return None

    pt = len(_PT_MARKERS.findall(t)) + (2 if _PT_CHARS.search(t) else 0)
    es = len(_ES_MARKERS.findall(t)) + (2 if _ES_CHARS.search(t) else 0)
    en = len(_EN_MARKERS.findall(t))
    id_score = len(_ID_MARKERS.findall(t))
    scores = {"pt": pt, "es": es, "en": en, "id": id_score}
    best = max(scores, key=scores.get)
    if scores[best] >= 1:
        return best
    return None


def resolve_content_language(
    *,
    api_language: str | None = None,
    title: str | None = None,
    country: str | None = None,
) -> str | None:
    """Prioridade: idioma da API do vídeo → título → país do canal."""
    lang = normalize_content_language(api_language)
    if lang:
        return lang
    lang = detect_language_from_title(title)
    if lang:
        return lang
    cc = (country or "").strip().upper()
    hint = _COUNTRY_LANG.get(cc)
    if hint:
        return hint
    return None


def normalized_filter_codes(codes: list[str] | None) -> list[str]:
    """Lista única de códigos base pedidos pelo utilizador."""
    out: list[str] = []
    for c in codes or []:
        n = normalize_content_language(c)
        if n and n not in out:
            out.append(n)
    return out


def sqlalchemy_content_language_filter(model: Any, codes: list[str] | None) -> Any | None:
    """Cláusula SQL: vídeo com content_language compatível com algum código pedido."""
    from sqlalchemy import and_, or_

    norms = normalized_filter_codes(codes)
    if not norms:
        return None
    col = model.content_language
    parts: list[Any] = []
    for n in norms:
        parts.append(col == n)
        parts.append(col.like(f"{n}-%"))
    return and_(col.isnot(None), or_(*parts))
