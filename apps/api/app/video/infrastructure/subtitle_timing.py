from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable, List


@dataclass
class SubtitleSegment:
    index: int
    start: float  # segundos
    end: float    # segundos
    text: str


_WS_RE = re.compile(r"\s+")
_CUE_SPLIT_RE = re.compile(r"(?<=[\.\!\?\;\:])\s+|(?<=,)\s+")


def _weight_for_text(text: str) -> float:
    """
    Peso aproximado de fala:
    - Palavras curtas (o, e, de) pesam pouco
    - Palavras maiores pesam mais (para não "correr" mais rápido que a narração)
    """
    words = [w for w in re.findall(r"\b[\w']+\b", text, flags=re.UNICODE) if w]
    if not words:
        return float(max(1, len(text)))
    total = 0.0
    for w in words:
        lw = len(w)
        if lw <= 2:
            total += 0.6
        elif lw <= 4:
            total += 1.0
        elif lw <= 7:
            total += 1.6
        else:
            total += 2.2
    return max(1.0, total)


def _two_line_wrap(text: str, *, max_line_chars: int = 24) -> str:
    """
    Força no máximo 2 linhas, quebrando no espaço mais próximo do meio.
    """
    t = _WS_RE.sub(" ", (text or "").strip())
    if not t:
        return ""
    if len(t) <= max_line_chars:
        return t
    if "\n" in t:
        parts = [p.strip() for p in t.splitlines() if p.strip()]
        t = " ".join(parts)
    if len(t) <= max_line_chars * 2:
        # Quebra no espaço mais próximo do meio
        mid = len(t) // 2
        left_space = t.rfind(" ", 0, mid)
        right_space = t.find(" ", mid)
        if left_space == -1 and right_space == -1:
            return t
        cut = left_space if (left_space != -1 and (right_space == -1 or (mid - left_space) <= (right_space - mid))) else right_space
        if cut and 1 < cut < len(t) - 1:
            return f"{t[:cut].strip()}\n{t[cut+1:].strip()}"
    return t


def split_paragraphs_into_cues(
    paragraphs: Iterable[str],
    *,
    max_chars: int = 45,
) -> List[str]:
    """
    Quebra parágrafos grandes em cues menores (sentenças) para evitar uma legenda gigante.
    """
    cues: List[str] = []
    for p in paragraphs:
        raw = _WS_RE.sub(" ", (p or "").strip())
        if not raw:
            continue

        parts = [s.strip() for s in _CUE_SPLIT_RE.split(raw) if s and s.strip()]
        if not parts:
            parts = [raw]

        buf = ""
        for s in parts:
            candidate = s if not buf else f"{buf} {s}"
            if len(candidate) <= max_chars:
                buf = candidate
                continue
            if buf:
                cues.append(_two_line_wrap(buf))
                buf = s
            else:
                # fallback: quebra hard por tamanho se uma sentença for enorme
                start = 0
                while start < len(s):
                    cues.append(_two_line_wrap(s[start : start + max_chars].strip()))
                    start += max_chars
                buf = ""
        if buf:
            cues.append(_two_line_wrap(buf))

    return [c for c in cues if c]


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

    weights = [_weight_for_text(p) for p in paras]
    total_weight = float(sum(weights)) or 1.0

    # Trabalhar em ms para evitar gaps por arredondamento.
    total_ms = int(round(total_duration * 1000))
    current_ms = 0
    segments: List[SubtitleSegment] = []
    min_ms = int(round(min_segment_duration * 1000))
    max_ms = int(round(max_segment_duration * 1000))

    for idx, (p, w) in enumerate(zip(paras, weights), start=1):
        raw_ms = int(round(total_ms * (w / total_weight)))
        dur_ms = max(min_ms, min(max_ms, raw_ms))
        start_ms = current_ms
        end_ms = min(total_ms, start_ms + dur_ms)
        if end_ms <= start_ms:
            continue
        segments.append(
            SubtitleSegment(
                index=idx,
                start=start_ms / 1000.0,
                end=end_ms / 1000.0,
                text=p,
            )
        )
        current_ms = end_ms
        if current_ms >= total_ms:
            break

    if segments:
        last = segments[-1]
        if int(round(last.end * 1000)) < total_ms:
            segments[-1] = SubtitleSegment(
                index=last.index,
                start=last.start,
                end=total_ms / 1000.0,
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

