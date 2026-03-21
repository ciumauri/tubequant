"""Monta o roteiro final a partir dos chunks validados (suavização de emendas)."""

from __future__ import annotations

import re
from typing import List

from app.script_modeling.domain.entities import TimeChunk
from app.script_modeling.domain.language import normalize_mirror_locale
from app.script_modeling.domain.pacing import count_words
from app.script_modeling.shared.text_cleaner import clean_pt_br


_PREFIXES_TO_TRIM = (
    "então,",
    "olá,",
    "bem-vindo de volta",
    "neste vídeo",
    "nesse vídeo",
    "oi,",
    "e aí,",
)

_PREFIXES_TO_TRIM_EN = (
    "so,",
    "hey,",
    "welcome back",
    "in this video",
    "hi,",
    "look,",
)

_PREFIXES_TO_TRIM_ES = (
    "entonces,",
    "mira,",
    "hola,",
    "en este vídeo",
    "en este video",
    "bienvenido",
    "oye,",
)


def _trim_intro_repeat(text: str, *, locale: str = "pt") -> str:
    t = text.strip()
    low = t.lower()
    if locale == "en":
        prefixes = _PREFIXES_TO_TRIM_EN
    elif locale == "es":
        prefixes = _PREFIXES_TO_TRIM_ES
    else:
        prefixes = _PREFIXES_TO_TRIM
    for p in prefixes:
        if low.startswith(p):
            t = t[len(p) :].lstrip(" ,—:-")
            break
    return t


def assemble_final_script(
    chunks: List[TimeChunk],
    *,
    target_word_count: int | None = None,
    tolerance_final: float = 0.10,
    output_language: str | None = None,
) -> tuple[str, str]:
    """
    Concatena modeled_text dos chunks validados; suaviza repetições de abertura.

    Returns:
        (full_script, status) onde status é SUCCESS ou WARNING.
    """
    loc = normalize_mirror_locale(output_language)
    ordered = sorted(
        [c for c in chunks if c.is_validated and (c.modeled_text or "").strip()],
        key=lambda c: c.sequence_index,
    )
    blocks: List[str] = []
    for i, ch in enumerate(ordered):
        raw = (ch.modeled_text or "").strip()
        if loc == "pt":
            text = clean_pt_br(raw)
        else:
            text = " ".join(raw.split())
        if i > 0:
            text = _trim_intro_repeat(text, locale=loc)
        if text:
            blocks.append(text)

    full = "\n\n".join(blocks)
    full = re.sub(r"\n{3,}", "\n\n", full).strip()
    actual = count_words(full)
    status = "SUCCESS"
    if target_word_count and target_word_count > 0:
        if actual < target_word_count * (1.0 - tolerance_final):
            status = "WARNING"
    return full, status
