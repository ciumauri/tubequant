"""Idioma do vídeo: metadados oficiais do YouTube (videos.list), sem adivinhar por país."""

from __future__ import annotations

import re
from typing import Any

# Alinhado a apps/web/lib/discovery-filter-categories.ts
FILTER_LANGUAGE_CODES: frozenset[str] = frozenset(
    {
        "en",
        "es",
        "ja",
        "ru",
        "ar",
        "id",
        "ko",
        "bn",
        "pt",
        "hi",
        "tr",
        "zh",
        "de",
        "fr",
        "it",
        "vi",
        "th",
        "ur",
    }
)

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
    "hi-in": "hi",
    "zh-cn": "zh",
    "zh-tw": "zh",
    "zh-hans": "zh",
    "zh-hant": "zh",
    "tr-tr": "tr",
    "fr-fr": "fr",
    "fr-ca": "fr",
    "de-de": "de",
    "it-it": "it",
    "iw": "he",
    "he-il": "he",
}

_INVALID_LANG = frozenset({"und", "zxx", "mul", "mis", "qaa", "qad", "root"})

# Só quando o YouTube não envia idioma: escrita não latina no título
_RE_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_RE_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F]")
_RE_CYRILLIC = re.compile(r"[\u0400-\u04FF]")
_RE_HIRAGANA_KATAKANA = re.compile(r"[\u3040-\u30FF]")
_RE_HANGUL = re.compile(r"[\uAC00-\uD7AF]")
_RE_BENGALI = re.compile(r"[\u0980-\u09FF]")
_RE_THAI = re.compile(r"[\u0E00-\u0E7F]")
_RE_CJK = re.compile(r"[\u4E00-\u9FFF]")


def normalize_content_language(raw: str | None) -> str | None:
    """BCP-47 / YouTube → ISO 639-1 (ex.: fr-FR → fr)."""
    if not raw or not str(raw).strip():
        return None
    s = str(raw).strip().lower().replace("_", "-")
    if s in _ALIASES:
        return _ALIASES[s]
    base = s.split("-")[0]
    if base in _ALIASES:
        return _ALIASES[base]
    if base in _INVALID_LANG:
        return None
    if len(base) == 2 and base.isalpha():
        return base
    return None


def language_from_channel_snippet(snippet: dict[str, Any] | None) -> str | None:
    """
    Idioma principal do canal (channels.list → snippet.defaultLanguage).
    É o metadado que o criador define na aba Sobre — não confundir com país (country).
    """
    if not snippet or not isinstance(snippet, dict):
        return None
    return normalize_content_language(snippet.get("defaultLanguage"))


def language_from_youtube_snippet(snippet: dict[str, Any] | None) -> str | None:
    """
    Idioma do vídeo (videos.list): faixa de áudio original → idioma do snippet → localizations.
    Equivalente API a «Configurações → Faixa de áudio» + metadados do upload.
    """
    if not snippet or not isinstance(snippet, dict):
        return None
    for field in ("defaultAudioLanguage", "defaultLanguage"):
        lang = normalize_content_language(snippet.get(field))
        if lang:
            return lang
    locs = snippet.get("localizations")
    if isinstance(locs, dict) and len(locs) == 1:
        only_key = next(iter(locs.keys()))
        return normalize_content_language(str(only_key))
    return None


def detect_script_language_from_title(title: str | None) -> str | None:
    """Fallback mínimo: só alfabetos não latinos (nunca chuta pt/en/es/fr por palavras)."""
    if not title or not str(title).strip():
        return None
    t = str(title).strip()
    if _RE_DEVANAGARI.search(t):
        return "hi"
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
    if _RE_CJK.search(t):
        return "zh"
    if _RE_THAI.search(t):
        return "th"
    return None


def resolve_content_language(
    *,
    api_language: str | None = None,
    title: str | None = None,
    country: str | None = None,
    snippet: dict[str, Any] | None = None,
    channel_default_language: str | None = None,
    channel_snippet: dict[str, Any] | None = None,
) -> str | None:
    """
    Idioma do conteúdo (metadados oficiais, sem país→idioma nem palavras-chave):
    1) Vídeo: defaultAudioLanguage → defaultLanguage → localizations
    2) Canal: defaultLanguage (aba Sobre)
    3) Escrita não latina no título (só se 1–2 vazios)

    País (country) é localização geográfica, não idioma.
    """
    del country
    lang = language_from_youtube_snippet(snippet) if snippet else None
    if not lang:
        lang = normalize_content_language(api_language)
    if not lang:
        lang = language_from_channel_snippet(channel_snippet)
    if not lang:
        lang = normalize_content_language(channel_default_language)
    if lang:
        return lang
    return detect_script_language_from_title(title)


def detect_language_from_title(title: str | None) -> str | None:
    return detect_script_language_from_title(title)


def prefer_localized_video_title(
    scraper_title: str | None,
    api_title: str | None,
    *,
    country: str | None = None,
) -> str | None:
    """Mantém título do scraper em PT quando a API devolve título em inglês (locale BR)."""
    st = (scraper_title or "").strip()
    at = (api_title or "").strip()
    if not at:
        return st or None
    if not st or st == at:
        return at
    cc = (country or "").strip().upper()
    if cc not in ("BR", "PT"):
        return at
    if any(c in st for c in "ãõ") and "ã" not in at and "õ" not in at:
        return st
    return at


def normalized_filter_codes(codes: list[str] | None) -> list[str]:
    out: list[str] = []
    for c in codes or []:
        n = normalize_content_language(c)
        if n and n not in out:
            out.append(n)
    return out


def sqlalchemy_content_language_filter(model: Any, codes: list[str] | None) -> Any | None:
    from sqlalchemy import and_, or_

    norms = normalized_filter_codes(codes)
    if not norms:
        return None
    col = model.content_language
    return and_(col.isnot(None), or_(*[col == n for n in norms]))
