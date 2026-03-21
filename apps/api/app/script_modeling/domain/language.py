"""
Idioma da modelagem espelhada: o pipeline é multi-idioma.
Não assumir PT-BR — derivar de locale/código (pt-BR, en-US, es, …).
"""

from __future__ import annotations

from typing import Literal

MirrorLocale = Literal["pt", "en", "es"]


def normalize_mirror_locale(language: str | None) -> MirrorLocale:
    """
    Mapeia códigos BCP-47 / abreviações para o conjunto de prompts disponíveis.

    - pt* → português (limpeza PT-BR no assembler)
    - en* → inglês
    - es* → espanhol
    - ausente ou idioma sem template dedicado → **en** (fallback internacional, não PT)
    """
    if not language or not str(language).strip():
        return "en"
    l = str(language).strip().lower().replace("_", "-")
    if l.startswith("pt"):
        return "pt"
    if l.startswith("es"):
        return "es"
    if l.startswith("en"):
        return "en"
    return "en"
