from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List


@dataclass
class SubtitleSegment:
    index: int
    start: float  # segundos
    end: float    # segundos
    text: str


def _format_timestamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h = ms // (3600 * 1000)
    ms %= 3600 * 1000
    m = ms // (60 * 1000)
    ms %= 60 * 1000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_subtitle_segments_from_paragraphs(
    paragraphs: Iterable[str],
    total_duration: float,
    *,
    min_segment_duration: float = 1.0,
    max_segment_duration: float = 10.0,
) -> List[SubtitleSegment]:
    """
    Gera segmentos de legenda distribuindo o tempo proporcionalmente ao tamanho do texto.

    - `total_duration`: duração total (segundos) do áudio/vídeo.
    - Estratégia leve: peso = número de caracteres de cada parágrafo.
    """
    paras = [p.strip() for p in paragraphs if p and p.strip()]
    if not paras or total_duration <= 0:
        return []

    weights = [max(1, len(p)) for p in paras]
    total_weight = float(sum(weights))
    current = 0.0
    segments: List[SubtitleSegment] = []

    for idx, (p, w) in enumerate(zip(paras, weights), start=1):
        raw_dur = total_duration * (w / total_weight)
        dur = max(min_segment_duration, min(max_segment_duration, raw_dur))
        start = current
        end = min(total_duration, start + dur)
        if end <= start:
            continue
        segments.append(SubtitleSegment(index=idx, start=start, end=end, text=p))
        current = end
        if current >= total_duration:
            break

    if segments:
        last = segments[-1]
        if last.end < total_duration:
            segments[-1] = SubtitleSegment(
                index=last.index,
                start=last.start,
                end=total_duration,
                text=last.text,
            )

    return segments


def write_srt_file_from_segments(segments: Iterable[SubtitleSegment], path: str) -> str:
    """
    Escreve um arquivo .srt a partir dos segmentos calculados.
    """
    seg_list = list(segments)
    if not seg_list:
        return path

    lines: list[str] = []
    for seg in seg_list:
        start_ts = _format_timestamp(seg.start)
        end_ts = _format_timestamp(seg.end)
        lines.append(str(seg.index))
        lines.append(f"{start_ts} --> {end_ts}")
        lines.append(seg.text)
        lines.append("")

    content = "\n".join(lines).rstrip() + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path

