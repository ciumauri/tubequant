"""Monta o roteiro final a partir dos chunks validados (suavização de emendas)."""

from __future__ import annotations

import re
from typing import List

from app.script_modeling.domain.entities import TimeChunk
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


def _trim_intro_repeat(text: str) -> str:
    t = text.strip()
    low = t.lower()
    for p in _PREFIXES_TO_TRIM:
        if low.startswith(p):
            t = t[len(p) :].lstrip(" ,—:-")
            break
    return t


def assemble_final_script(
    chunks: List[TimeChunk],
    *,
    target_word_count: int | None = None,
    tolerance_final: float = 0.10,
) -> tuple[str, str]:
    """
    Concatena modeled_text dos chunks validados; suaviza repetições de abertura.

    Returns:
        (full_script, status) onde status é SUCCESS ou WARNING.
    """
    ordered = sorted(
        [c for c in chunks if c.is_validated and (c.modeled_text or "").strip()],
        key=lambda c: c.sequence_index,
    )
    blocks: List[str] = []
    for i, ch in enumerate(ordered):
        text = clean_pt_br((ch.modeled_text or "").strip())
        if i > 0:
            text = _trim_intro_repeat(text)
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
