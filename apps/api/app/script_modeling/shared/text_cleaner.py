"""Limpeza de texto PT-BR para narração (evita 'tu', formalismos comuns de PT-PT)."""

from __future__ import annotations

import re


_TU_PATTERNS = [
    (re.compile(r"\btu\s+", re.I), "você "),
    (re.compile(r"\bteu\b", re.I), "seu"),
    (re.compile(r"\bteus\b", re.I), "seus"),
    (re.compile(r"\bte\b(?=\s)", re.I), "você"),
    (re.compile(r"\bvós\b", re.I), "vocês"),
]


def clean_pt_br(text: str) -> str:
    """Normaliza espaços e reduz marcas óbvias de PT-PT / 'tu' no texto."""
    if not text:
        return ""
    t = " ".join(text.split())
    for rx, repl in _TU_PATTERNS:
        t = rx.sub(repl, t)
    t = re.sub(r" {2,}", " ", t).strip()
    return t
