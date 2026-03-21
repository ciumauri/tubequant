"""Cálculo de ritmo (WPM) e metas de palavras."""

from __future__ import annotations


def count_words(text: str) -> int:
    if not text or not text.strip():
        return 0
    return len(text.split())


def compute_wpm(word_count: int, duration_minutes: float) -> float:
    if duration_minutes <= 0:
        return 0.0
    return word_count / duration_minutes


def duration_minutes_from_sec(seconds: float) -> float:
    return max(seconds / 60.0, 1e-6)


def target_words_for_segment(
    *,
    segment_duration_sec: float,
    reference_wpm: float,
) -> int:
    """Meta de palavras para um trecho, mantendo o WPM de referência."""
    mins = segment_duration_sec / 60.0
    return max(1, int(round(reference_wpm * mins)))
