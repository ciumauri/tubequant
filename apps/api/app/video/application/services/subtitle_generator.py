"""
Gera ficheiros .srt por beat: cue única (estático) ou várias cues (timestamps relativos ao beat).

Com ``subtitle_cues``, cada entrada no SRT aparece no intervalo [start, end] dentro do beat [0, duration_sec].
O FFmpegRecipeBuilder não precisa de alterações — só consome o .srt gerado.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional, Tuple

from app.schemas.render import RenderSegment, SubtitleCue


def format_srt_timestamp(seconds: float) -> str:
    """Formato SRT: HH:MM:SS,mmm."""
    if seconds < 0:
        seconds = 0.0
    ms_total = int(round(seconds * 1000))
    ms = ms_total % 1000
    s_total = ms_total // 1000
    s = s_total % 60
    m_total = s_total // 60
    m = m_total % 60
    h = m_total // 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _sanitize_srt_text(text: str) -> str:
    """Remove marcadores que quebram o formato de cue; preserva quebras de linha."""
    t = text.replace("\r\n", "\n").strip()
    if not t:
        return " "
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t


def normalize_cues_for_beat(
    cues: List[SubtitleCue],
    beat_duration_sec: float,
) -> List[Tuple[str, float, float]]:
    """
    Ordena por ``start``, faz clamp a ``[0, beat_duration_sec]``, ignora intervalos vazios.
    """
    beat_duration_sec = max(0.0, float(beat_duration_sec))
    out: List[Tuple[str, float, float]] = []
    for c in cues:
        w = (c.word or "").strip() or " "
        start = max(0.0, min(float(c.start), beat_duration_sec))
        end = max(0.0, min(float(c.end), beat_duration_sec))
        if end < start:
            start, end = end, start
        if end - start <= 1e-6:
            continue
        out.append((w, start, end))
    out.sort(key=lambda x: x[1])
    return out


def write_dynamic_beat_srt(path: Path, cues: List[SubtitleCue], beat_duration_sec: float) -> None:
    """Várias cues num único ficheiro .srt (legendas dinâmicas por palavra/frase)."""
    normalized = normalize_cues_for_beat(cues, beat_duration_sec)
    if not normalized:
        raise ValueError("Lista de cues vazia ou sem intervalos válidos após normalização.")
    path.parent.mkdir(parents=True, exist_ok=True)
    blocks: List[str] = []
    for idx, (word, start, end) in enumerate(normalized, start=1):
        lines = _sanitize_srt_text(word).split("\n")
        blocks.append(str(idx))
        blocks.append(f"{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}")
        blocks.extend(lines)
        blocks.append("")
    path.write_text("\n".join(blocks).rstrip() + "\n", encoding="utf-8")


def write_atomic_beat_srt(path: Path, text: str, duration_sec: float) -> None:
    """Um único bloco de legenda cobrindo [0, duration_sec]."""
    body = _sanitize_srt_text(text)
    lines = body.split("\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    out_lines = [
        "1",
        f"{format_srt_timestamp(0.0)} --> {format_srt_timestamp(duration_sec)}",
        *lines,
        "",
    ]
    path.write_text("\n".join(out_lines), encoding="utf-8")


def write_beat_srts_for_segments(
    segments: List[RenderSegment],
    work_dir: str,
    *,
    burn_subtitles: bool,
) -> List[Optional[str]]:
    """
    Para cada segmento na ordem da lista, escreve ``beat_{i}.srt`` quando há burn.

    Prioridade: ``subtitle_cues`` → senão ``subtitle_text`` atómico.
    Se ``cues`` existir mas normalizar vazio, usa ``subtitle_text`` como fallback quando disponível.
    """
    root = Path(work_dir)
    paths: List[Optional[str]] = []
    for i, seg in enumerate(segments):
        if not burn_subtitles:
            paths.append(None)
            continue

        p = root / f"beat_{i:03d}.srt"

        if seg.subtitle_cues:
            norm = normalize_cues_for_beat(seg.subtitle_cues, seg.duration_sec)
            if norm:
                write_dynamic_beat_srt(p, seg.subtitle_cues, seg.duration_sec)
                paths.append(str(p.resolve()))
                continue
            raw_fb = (seg.subtitle_text or "").strip()
            if raw_fb:
                write_atomic_beat_srt(p, raw_fb, seg.duration_sec)
                paths.append(str(p.resolve()))
            else:
                paths.append(None)
            continue

        raw = (seg.subtitle_text or "").strip()
        if raw:
            write_atomic_beat_srt(p, raw, seg.duration_sec)
            paths.append(str(p.resolve()))
        else:
            paths.append(None)
    return paths
