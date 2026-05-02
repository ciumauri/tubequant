"""Domínio thumbnail: só tipos, idioma, prompt de imagem e parsing LLM — sem heurística de ideias."""

from app.thumbnail.domain.thumbnail_types import ARCHETYPE_EMOTION
from app.thumbnail.domain.thumbnail_i18n import ThumbnailLang, normalize_thumbnail_lang

__all__ = [
    "ARCHETYPE_EMOTION",
    "ThumbnailLang",
    "normalize_thumbnail_lang",
]
