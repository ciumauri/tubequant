"""
Transcrição de vídeos do YouTube com timestamps (legendas públicas).
Usado pelo Meu Lançamento para alimentar o pipeline Map-Reduce de modelagem 1:1.
"""

from __future__ import annotations

import logging
from typing import Any, List

logger = logging.getLogger(__name__)

# Preferência de idioma para *escolher* entre transcrições disponíveis. Não filtra: se
# nenhuma das preferidas estiver disponível, pegamos qualquer idioma — LLMs modernos
# (Gemini 2.5 Flash, GPT-4o, Claude, Groq) leem qualquer idioma e o pipeline já força
# o idioma de saída no prompt. Filtrar por idioma só desperdiça vídeos onde o YouTube
# só tem auto-gerado em hindi/japonês/etc.
_PREFERRED_LANGS = ("pt", "pt-BR", "en", "en-US", "en-GB", "es")


def _select_best_transcript(transcript_list: Any) -> Any | None:
    """Escolhe a melhor transcrição: manual > auto, e dentro de cada categoria,
    prefere idiomas pt/en/es e cai para qualquer outro idioma como último recurso."""
    items = list(transcript_list)
    if not items:
        return None

    def _rank(t: Any) -> tuple[int, int]:
        manual_priority = 0 if not getattr(t, "is_generated", True) else 1
        lang = (getattr(t, "language_code", "") or "").lower()
        try:
            lang_priority = _PREFERRED_LANGS.index(lang)
        except ValueError:
            lang_priority = len(_PREFERRED_LANGS)
        return (manual_priority, lang_priority)

    items.sort(key=_rank)
    return items[0]


def fetch_youtube_transcript_segments(video_id: str) -> List[dict[str, Any]] | None:
    """
    Retorna lista de dicts compatíveis com parse_whisper_like_segments:
    {"start": float, "end": float, "text": str}.

    Usa youtube-transcript-api (legendas automáticas ou manuais) em **qualquer
    idioma disponível**. Retorna None só se o vídeo não tem nenhuma legenda, está
    privado, geo-bloqueado ou o IP foi bloqueado pelo YouTube.
    """
    vid = (video_id or "").strip()
    if not vid or len(vid) < 6:
        return None

    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore[import-untyped]
    except ImportError:
        logger.warning("youtube_transcript_api não instalado")
        return None

    api = YouTubeTranscriptApi()
    fetched: Any = None
    chosen_lang = ""
    chosen_generated: bool | None = None

    try:
        transcript_list = api.list(vid)
        chosen = _select_best_transcript(transcript_list)
        if chosen is None:
            logger.info("Transcrição indisponível para %s: nenhum transcript listado", vid)
            return None
        chosen_lang = getattr(chosen, "language_code", "") or ""
        chosen_generated = getattr(chosen, "is_generated", None)
        fetched = chosen.fetch()
    except Exception as e:
        # TranscriptsDisabled, VideoUnavailable, IpBlocked, RequestBlocked, etc.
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
    logger.info(
        "Transcrição YouTube %s: %s segmentos (lang=%s, generated=%s)",
        vid,
        len(out),
        chosen_lang or "?",
        chosen_generated,
    )
    return out
