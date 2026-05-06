"""
Ritmo de edição assimétrico (jitter determinístico) para o Guia Viral de Produção.

Evita cadência idêntica cena a cena (ex.: sempre 7s), alinhado a uma edição mais orgânica:
durações variam de forma reproduzível por índice (mesmo guia → mesmos tempos).
"""

from __future__ import annotations

import hashlib
from typing import Tuple


def _u01_from_index(i: int, salt: bytes = b"tubequant|scene-jitter|v1") -> float:
    """Pseudo-aleatório em [0, 1) estável entre processos (não usa hash() de Python)."""
    h = hashlib.blake2b(salt + str(int(i)).encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(h, "big") / float(2**64)


def jitter_duration_seconds_at_index(
    i: int,
    *,
    base: float = 6.8,
    spread: float = 0.36,
    lo_cap: float = 2.4,
    hi_cap: float = 12.5,
) -> float:
    """Duração sugerida da cena `i` (segundos), com flutuação ~±spread em torno de `base`."""
    u = _u01_from_index(i)
    lo = max(lo_cap, base * (1.0 - spread))
    hi = min(hi_cap, base * (1.0 + spread))
    d = lo + u * (hi - lo)
    d = max(lo_cap, min(hi_cap, d))
    return round(d, 2)


def cumulative_scene_time_bounds(i: int) -> Tuple[float, float]:
    """(start_sec, end_sec) da cena de índice global `i` (0-based), soma jitterada."""
    t = 0.0
    for j in range(i):
        t += jitter_duration_seconds_at_index(j)
    d = jitter_duration_seconds_at_index(i)
    return round(t, 2), round(t + d, 2)


def format_mm_ss_range_from_bounds(start_sec: float, end_sec: float) -> str:
    """Rótulo estilo `0:00-0:07` ou `12:03-12:09` (minutos inteiros, segundos 2 dígitos)."""
    sm, ss = divmod(int(start_sec), 60)
    em, es = divmod(int(end_sec), 60)
    return f"{sm}:{ss:02d}-{em}:{es:02d}"


def format_jittered_fallback_timestamp(global_scene_index: int) -> str:
    """Substitui timestamps fixos 7n–7(n+1) por linha de tempo com jitter por cena."""
    a, b = cumulative_scene_time_bounds(global_scene_index)
    return format_mm_ss_range_from_bounds(a, b)


def jitter_multiplier_for_row(row_index: int) -> float:
    """Multiplicador em ~[0.84, 1.20] para aplicar sobre duração derivada de palavras."""
    u = _u01_from_index(row_index, salt=b"tubequant|word-jitter|v1")
    return round(0.84 + u * 0.36, 4)
