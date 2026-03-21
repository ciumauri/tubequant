"""
Divide a transcrição em janelas temporais (ex.: 120 s).

Estratégia: primeiro quebra segmentos muito longos no tempo; depois acumula até cruzar o limite.
"""

from __future__ import annotations

import logging
import math
from typing import List

from app.script_modeling.domain.entities import TimeChunk, TranscriptSegment
from app.script_modeling.domain.pacing import count_words

logger = logging.getLogger(__name__)


def _split_long_segments(
    segments: List[TranscriptSegment],
    max_span: float,
) -> List[TranscriptSegment]:
    """Evita um único segmento de 10 min com texto inteiro (quebraria uma janela só)."""
    out: List[TranscriptSegment] = []
    for s in segments:
        dur = max(s.end - s.start, 1e-6)
        if dur <= max_span + 1e-3:
            out.append(s)
            continue
        words = (s.text or "").split()
        if not words:
            out.append(s)
            continue
        n_parts = max(1, math.ceil(dur / max_span))
        n_words = len(words)
        idx = 0
        t0 = s.start
        for p in range(n_parts):
            t1 = s.start + (p + 1) * (dur / n_parts) if p < n_parts - 1 else s.end
            take = n_words - idx if p == n_parts - 1 else max(1, n_words // n_parts)
            chunk_w = words[idx : idx + take]
            idx += len(chunk_w)
            out.append(TranscriptSegment(t0, t1, " ".join(chunk_w)))
            t0 = t1
            if idx >= n_words:
                break
    return out


def segment_by_time(
    segments: List[TranscriptSegment],
    interval_seconds: float = 120.0,
) -> List[TimeChunk]:
    if not segments:
        return []

    segments = _split_long_segments(segments, interval_seconds)

    chunks: List[TimeChunk] = []
    buf: List[str] = []
    chunk_start = segments[0].start
    next_break = chunk_start + interval_seconds
    seq = 0

    for seg in segments:
        t = (seg.text or "").strip()
        if t:
            buf.append(t)

        if seg.end >= next_break - 1e-6:
            original = " ".join(buf).strip()
            if original:
                wc = count_words(original)
                dur = max(seg.end - chunk_start, 0.1)
                if dur > interval_seconds * 1.5:
                    logger.warning(
                        "Chunk %s longo (%.1fs > %.1fs): segmentos muito grandes; "
                        "considere transcrição com segmentos menores.",
                        seq,
                        dur,
                        interval_seconds,
                    )
                chunks.append(
                    TimeChunk(
                        sequence_index=seq,
                        start_sec=chunk_start,
                        end_sec=seg.end,
                        original_text=original,
                        word_count_orig=wc,
                    )
                )
                seq += 1
            buf = []
            chunk_start = seg.end
            next_break = chunk_start + interval_seconds

    if buf:
        original = " ".join(buf).strip()
        if original:
            chunks.append(
                TimeChunk(
                    sequence_index=seq,
                    start_sec=chunk_start,
                    end_sec=segments[-1].end,
                    original_text=original,
                    word_count_orig=count_words(original),
                )
            )

    return chunks
