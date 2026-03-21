"""
Parser de transcrições (Whisper JSON, lista de dicts genérica).

Formato esperado em JSON (lista):
[{"start": 0.0, "end": 2.5, "text": "..."}, ...]
"""

from __future__ import annotations

from typing import Any, List, Sequence

from app.script_modeling.domain.entities import TranscriptSegment


def parse_whisper_like_segments(raw: Sequence[dict[str, Any]]) -> List[TranscriptSegment]:
    out: List[TranscriptSegment] = []
    for row in raw:
        try:
            start = float(row.get("start", 0))
            end = float(row.get("end", start))
            text = str(row.get("text", "") or "").strip()
            if not text and end <= start:
                continue
            out.append(TranscriptSegment(start=start, end=end, text=text))
        except (TypeError, ValueError):
            continue
    return out


def segments_total_duration(segments: List[TranscriptSegment]) -> float:
    if not segments:
        return 0.0
    return max(0.0, max(s.end for s in segments) - min(s.start for s in segments))
