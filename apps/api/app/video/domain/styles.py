"""
Presets de burn-in para o filtro FFmpeg ``subtitles=...:force_style=``.

Strings em formato ASS/Libass (PrimaryColour BGR ``&HAABBGGRR``). Chaves estáveis para o Kit (`subtitle`).
"""

from __future__ import annotations

from enum import Enum
from typing import Optional


class StitchSubtitleStyle(str, Enum):
    """Chaves aceites em ``RenderRecipe.subtitle_style`` / payload ``subtitle_style``."""

    SUBTITLE = "subtitle"
    VIRAL = "viral"
    IMPACT = "impact"


# Catálogo: evita strings enormes no FFmpegRecipeBuilder.
_STITCH_SUBTITLE_FORCE_STYLE: dict[str, str] = {
    # Legível em baixo (Shorts clássico).
    StitchSubtitleStyle.SUBTITLE.value: (
        "Alignment=2,MarginV=72,Fontsize=26,Outline=2,Bold=0,"
        "PrimaryColour=&HFFFFFF&,OutlineColour=&H80000000&"
    ),
    # Centro da imagem, amarelo alto contraste (look “viral” / hook).
    StitchSubtitleStyle.VIRAL.value: (
        "Alignment=5,MarginV=0,Fontsize=32,Outline=3,Bold=-1,"
        "PrimaryColour=&H0000FFFF&,OutlineColour=&HC0000000&"
    ),
    # Inferior, maior impacto / sombra.
    StitchSubtitleStyle.IMPACT.value: (
        "Alignment=2,MarginV=48,Fontsize=34,Outline=4,Bold=-1,"
        "PrimaryColour=&HFFFFFF&,OutlineColour=&H80000000&,Shadow=2"
    ),
}

DEFAULT_STITCH_SUBTITLE_STYLE_KEY = StitchSubtitleStyle.SUBTITLE.value


def resolve_stitch_subtitle_force_style(style_key: Optional[str]) -> str:
    """
    Devolve a string ``force_style`` para o preset dado.
    Chave desconhecida ou vazia → mesmo aspecto que ``subtitle``.
    """
    k = (style_key or "").strip().lower()
    return _STITCH_SUBTITLE_FORCE_STYLE.get(
        k,
        _STITCH_SUBTITLE_FORCE_STYLE[DEFAULT_STITCH_SUBTITLE_STYLE_KEY],
    )
