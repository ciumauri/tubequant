from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional

from app.video.infrastructure.subtitle_timing import (
    build_subtitle_segments_from_paragraphs,
    split_paragraphs_into_cues,
    write_srt_file_from_segments,
)


class SubtitleMethod(str, Enum):
    HEURISTIC = "HEURISTIC"
    WHISPER = "WHISPER"


@dataclass
class SubtitleService:
    """
    Serviço unificado: hoje mantém a heurística.
    (Whisper pode ser plugado depois sem tocar no worker.)
    """

    def generate_subtitles(
        self,
        *,
        output_path: str,
        method: SubtitleMethod = SubtitleMethod.HEURISTIC,
        # Heurística
        paragraphs: Optional[list[str]] = None,
        total_duration: Optional[float] = None,
        max_chars: int = 45,
        max_words: int = 8,
        # Whisper (stub)
        audio_path: Optional[str] = None,
        **_kwargs: Any,
    ) -> Dict[str, Any]:
        if method == SubtitleMethod.WHISPER:
            raise NotImplementedError("WHISPER ainda não está integrado neste branch.")

        cues = split_paragraphs_into_cues(paragraphs or [], max_chars=max_chars)
        segments = build_subtitle_segments_from_paragraphs(
            cues,
            total_duration=float(total_duration or 0.0),
            min_segment_duration=1.2,
            max_segment_duration=6.0,
        )
        write_srt_file_from_segments(segments, output_path)
        return {"output_path": output_path, "segments": len(segments)}


def get_subtitle_service() -> SubtitleService:
    return SubtitleService()

