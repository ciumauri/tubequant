"""
Contrato de domínio para o stitch (colagem): mapa de montagem a partir da narração + assets do Kit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Literal, Optional

AssetType = Literal["video", "image"]


@dataclass(frozen=True)
class SubtitleCue:
    """Uma palavra ou fragmento com timestamps relativos ao início do beat (0 = arranque do áudio do beat)."""

    word: str
    start: float
    end: float


@dataclass
class RenderSegment:
    """Um beat na timeline: áudio medido + visual a cortar/esticar."""

    index: int
    audio_path: str
    visual_path: str
    duration_sec: float
    asset_type: AssetType = "video"
    #: Texto para burn-in (uma cue SRT em [0, duration_sec]); opcional.
    subtitle_text: Optional[str] = None
    #: Legendas dinâmicas por palavra/frase (várias cues no mesmo .srt do beat). Se preenchido, tem prioridade sobre ``subtitle_text``.
    subtitle_cues: Optional[List[SubtitleCue]] = None


@dataclass
class RenderRecipe:
    """Entrada do FFmpegRecipeBuilder / RenderStitchService."""

    job_id: str
    segments: List[RenderSegment]
    output_format: str = "mp4"
    resolution: str = "1080x1920"  # "WxH", ex.: vertical para Shorts
    allow_partial_render: bool = False
    #: Se True e houver ``subtitle_cues`` ou ``subtitle_text`` por beat, gera .srt e ``subtitles=`` no FFmpeg.
    burn_subtitles: bool = True
    #: Preset visual burn-in: ``subtitle`` | ``viral`` | ``impact`` (ver ``app.video.domain.styles``).
    subtitle_style: str = "subtitle"

    def sorted_segments(self) -> List[RenderSegment]:
        return sorted(self.segments, key=lambda s: s.index)


def recipe_from_request_payload(
    job_id: str,
    payload: Dict[str, Any],
) -> RenderRecipe:
    """Monta RenderRecipe a partir do JSON guardado na tarefa (request_payload_json)."""
    segs_raw = payload.get("segments") or []
    segments: List[RenderSegment] = []
    for s in segs_raw:
        at = s.get("asset_type") or "video"
        if at not in ("video", "image"):
            at = "video"
        st_raw = s.get("subtitle_text")
        if st_raw is None:
            subtitle_text = None
        else:
            subtitle_text = str(st_raw).strip() or None
        cues_raw = s.get("cues")
        subtitle_cues: Optional[List[SubtitleCue]] = None
        if isinstance(cues_raw, list) and len(cues_raw) > 0:
            parsed: List[SubtitleCue] = []
            for c in cues_raw:
                if not isinstance(c, dict):
                    continue
                w = (c.get("word") or c.get("text") or "")
                w = str(w).strip() if w is not None else ""
                parsed.append(
                    SubtitleCue(
                        word=w if w else " ",
                        start=float(c["start"]),
                        end=float(c["end"]),
                    )
                )
            subtitle_cues = parsed if parsed else None

        segments.append(
            RenderSegment(
                index=int(s["index"]),
                audio_path=str(s["audio_path"]),
                visual_path=str(s["visual_path"]),
                duration_sec=float(s["duration_sec"]),
                asset_type=at,  # type: ignore[arg-type]
                subtitle_text=subtitle_text,
                subtitle_cues=subtitle_cues,
            )
        )
    return RenderRecipe(
        job_id=job_id,
        segments=segments,
        output_format=str(payload.get("output_format") or "mp4"),
        resolution=str(payload.get("resolution") or "1080x1920"),
        allow_partial_render=bool(payload.get("allow_partial_render")),
        burn_subtitles=bool(payload.get("burn_subtitles", True)),
        subtitle_style=str(payload.get("subtitle_style") or "subtitle").strip().lower() or "subtitle",
    )


def effective_segments_for_stitch(
    recipe: RenderRecipe,
    failed_indices: Optional[List[int]],
) -> List[RenderSegment]:
    """
    Beats que entram no FFmpeg: ordenados por index; falhas excluídas só se allow_partial_render.
    """
    ordered = recipe.sorted_segments()
    if not failed_indices:
        return ordered
    if not recipe.allow_partial_render:
        raise ValueError(
            "Há índices falhados (narração) e allow_partial_render=False — abortar stitch."
        )
    failed_set = set(int(i) for i in failed_indices)
    return [s for s in ordered if s.index not in failed_set]
