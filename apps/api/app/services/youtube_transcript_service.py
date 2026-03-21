"""
Transcrição de vídeos do YouTube com timestamps (legendas públicas).
Usado pelo Meu Lançamento para alimentar o pipeline Map-Reduce de modelagem 1:1.
"""

from __future__ import annotations

import logging
from typing import Any, List

logger = logging.getLogger(__name__)


def fetch_youtube_transcript_segments(video_id: str) -> List[dict[str, Any]] | None:
    """
    Retorna lista de dicts compatíveis com parse_whisper_like_segments:
    {"start": float, "end": float, "text": str}.

    Usa youtube-transcript-api (legendas automáticas ou manuais).
    Retorna None se indisponível (sem legenda, IP bloqueado, etc.).
    """
    vid = (video_id or "").strip()
    if not vid or len(vid) < 6:
        return None

    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore[import-untyped]
    except ImportError:
        logger.warning("youtube_transcript_api não instalado")
        return None

    langs = ("pt", "pt-BR", "en", "en-US", "en-GB", "es")
    try:
        api = YouTubeTranscriptApi()
        fetched = api.fetch(vid, languages=langs)
    except Exception as e:
        # NoTranscriptFound, TranscriptsDisabled, VideoUnavailable, IpBlocked, etc.
        logger.info("Transcrição indisponível para %s: %s", vid, e)
        return None

    out: List[dict[str, Any]] = []
    for sn in getattr(fetched, "snippets", []) or []:
        try:
            start = float(getattr(sn, "start", 0))
            dur = float(getattr(sn, "duration", 0) or 0)
            text = (getattr(sn, "text", "") or "").replace("\n", " ").strip()
            if not text:
                continue
            end = start + max(dur, 0.2)
            out.append({"start": start, "end": end, "text": text})
        except (TypeError, ValueError):
            continue

    if not out:
        return None
    logger.info("Transcrição YouTube %s: %s segmentos", vid, len(out))
    return out
