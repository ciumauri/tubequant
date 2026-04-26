"""
Normalização de capítulos YouTube gerados por LLM: timestamps dentro da duração do vídeo.
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

CHAPTER_LINE_RE = re.compile(r"^(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)$")


def parse_timestamp_to_seconds(ts: str) -> Optional[float]:
    """Converte M:SS, MM:SS ou H:MM:SS em segundos."""
    raw = (ts or "").strip()
    if not raw:
        return None
    parts = raw.split(":")
    try:
        nums = [int(p) for p in parts]
        if len(nums) == 2:
            m, s = nums
            return float(m * 60 + s)
        if len(nums) == 3:
            h, m, s = nums
            return float(h * 3600 + m * 60 + s)
    except ValueError:
        return None
    return None


def format_seconds_for_youtube_chapter(sec: float) -> str:
    """Formata para o estilo comum em descrições YouTube (M:SS ou H:MM:SS)."""
    s = max(0, int(round(sec)))
    h = s // 3600
    m = (s % 3600) // 60
    rs = s % 60
    if h > 0:
        return f"{h}:{m:02d}:{rs:02d}"
    return f"{m}:{rs:02d}"


def estimate_duration_seconds_from_script(text: str, wpm: float = 155.0) -> float:
    """Estima duração falada a partir do roteiro (fallback quando o cliente não envia duração)."""
    words = len((text or "").split())
    if words <= 0:
        return 60.0
    sec = (words / max(1.0, wpm)) * 60.0
    return max(30.0, min(7200.0, sec))


def _parse_chapter_lines(chapters: str) -> List[Tuple[float, str]]:
    raw = (chapters or "").replace("\\n", "\n").replace("\\r", "")
    entries: List[Tuple[float, str]] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        m = CHAPTER_LINE_RE.match(line)
        if not m:
            continue
        sec = parse_timestamp_to_seconds(m.group(1))
        if sec is None:
            continue
        title = (m.group(2) or "").strip() or "Chapter"
        entries.append((sec, title))
    return entries


def _monotonic_clamped_seconds(
    pairs: List[Tuple[float, str]],
    max_seconds: float,
) -> List[Tuple[int, str]]:
    """Arredonda, garante ordem não decrescente e não ultrapassa max_seconds."""
    if not pairs:
        return [(0, "Video")]
    out: List[Tuple[int, str]] = []
    prev = -1
    cap = max(1.0, float(max_seconds))
    for s, t in pairs:
        si = int(min(cap, max(0.0, round(s))))
        if si <= prev:
            si = int(min(cap, prev + 1))
        if si > cap:
            break
        prev = si
        out.append((si, t))
    if not out:
        return [(0, "Video")]
    if out[0][0] > 0:
        out.insert(0, (0, "Intro"))
        fixed: List[Tuple[int, str]] = []
        p2 = -1
        for si, t in out:
            if si <= p2:
                si = min(int(cap), p2 + 1)
            if si > cap:
                break
            p2 = si
            fixed.append((si, t))
        out = fixed or [(0, "Video")]
    return out


def normalize_chapters_for_video_duration(chapters: str, max_seconds: float) -> str:
    """
    Garante que nenhum timestamp excede a duração do vídeo.
    Se o modelo inventou tempos além do fim (ex.: 6:00 num vídeo de 3:00), escala linearmente.
    """
    if max_seconds is None or max_seconds <= 0:
        return (chapters or "").strip()
    cap = float(max_seconds)
    entries = _parse_chapter_lines(chapters)
    if not entries:
        return "0:00 Video"

    max_t = max(s for s, _ in entries)
    if max_t > cap:
        scale = cap / max_t if max_t > 0 else 1.0
        entries = [(min(cap, s * scale), t) for s, t in entries]

    entries = [(s, t) for s, t in entries if s <= cap + 0.5]
    if not entries:
        return f"0:00 Video"

    entries.sort(key=lambda x: x[0])
    # remover duplicados de tempo quase iguais
    slim: List[Tuple[float, str]] = []
    for s, t in entries:
        if slim and abs(slim[-1][0] - s) < 0.75:
            continue
        slim.append((s, t))
    entries = slim

    final_pairs = _monotonic_clamped_seconds(entries, cap)
    lines = [f"{format_seconds_for_youtube_chapter(float(si))} {t}" for si, t in final_pairs]
    return "\n".join(lines)
