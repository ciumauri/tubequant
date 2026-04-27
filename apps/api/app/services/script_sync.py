"""
Sincronia roteiro ↔ cenas: calcula em qual segundo cada bloco de B-roll deve entrar.
Usado pelo Guia Viral de Produção (tempo ~155 palavras/min).

Quando as cenas já vêm alinhadas por **frase** (Motor F sentence-level), use
`calculate_sync_guide_from_aligned_scenes` para não redividir o roteiro em N blocos de palavras.
"""

from __future__ import annotations

import re
from typing import Any

from app.services.editing_rhythm import (
    format_mm_ss_range_from_bounds,
    jitter_multiplier_for_row,
)


def _parse_timestamp_range_to_seconds(ts: str) -> tuple[float, float]:
    """
    Interpreta labels como '0:00 - 0:15', '00:00-00:15', 'M:SS-M:SS'.
    Retorna (start_sec, end_sec).
    """
    raw = (ts or "").strip()
    if not raw:
        return 0.0, 0.0
    raw = raw.replace("–", "-").replace("—", "-")
    # Números M:SS ou MM:SS
    pat = r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})"
    m = re.search(pat, raw)
    if not m:
        return 0.0, 0.0
    m1, s1, m2, s2 = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
    start = m1 * 60 + s1
    end = m2 * 60 + s2
    return float(start), float(max(start, end))


def _timestamps_look_uniform(rows: list[dict[str, Any]], *, band: float = 1.2) -> bool:
    """Detecta grade fixa (ex.: sempre ~7s): durações muito parecidas em quase todas as linhas."""
    durs: list[float] = []
    for row in rows:
        ts = (row.get("timestamp") or "").strip()
        a, b = _parse_timestamp_range_to_seconds(ts)
        if b > a:
            durs.append(b - a)
    if len(durs) < 4:
        return False
    mean = sum(durs) / len(durs)
    if mean < 4.5 or mean > 9.5:
        return False
    return sum(1 for x in durs if abs(x - mean) <= band) >= max(4, int(len(durs) * 0.85))


def _retime_sync_guide_word_jitter(guide: list[dict[str, Any]], wpm: float = 155.0) -> None:
    """Recalcula timestamps com duração ≈ fala + multiplicador jitter (in-place)."""
    t = 0.0
    for i, row in enumerate(guide):
        nar = (row.get("narration") or "").strip()
        wc = len(nar.split()) if nar else 0
        words_per_sec = wpm / 60.0
        base = max(1.0, wc / words_per_sec) if wc else 4.5
        d = max(2.0, min(16.0, base * jitter_multiplier_for_row(i)))
        start = t
        end = t + d
        row["timestamp"] = format_mm_ss_range_from_bounds(start, end)
        row["duration_secs"] = round(end - start, 2)
        t = end


def calculate_sync_guide_from_aligned_scenes(
    scenes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Monta o guia a partir de cenas já sincronizadas (uma narração + um prompt por linha).

    Espera dicts com: audio_segment (narração literal), scene_description_pt (opcional),
    scene_prompt_en (ou prompt), timestamp_estimated (opcional).
    """
    guide: list[dict[str, Any]] = []
    for row in scenes:
        nar = (row.get("audio_segment") or row.get("narration") or "").strip()
        desc = (row.get("scene_description_pt") or row.get("scene_description") or "").strip()
        pr = (row.get("scene_prompt_en") or row.get("prompt") or "").strip()
        vpr = (row.get("video_prompt_en") or row.get("videoPromptEn") or "").strip()
        ts = (row.get("timestamp_estimated") or row.get("timestamp") or "").strip()
        start_sec, end_sec = _parse_timestamp_range_to_seconds(ts)
        if end_sec <= start_sec and ts:
            # fallback: pelo menos 1s
            end_sec = start_sec + 1.0
        duration = end_sec - start_sec if end_sec > start_sec else float(row.get("duration_secs") or 0.0)
        if duration <= 0 and nar:
            words = len(nar.split())
            duration = max(1.0, words / (155.0 / 60.0))
        guide.append(
            {
                "timestamp": ts or "00:00 - 00:00",
                "narration": nar,
                "scene_description": desc,
                "prompt": pr,
                "video_prompt": vpr,
                "duration_secs": round(duration, 2),
            }
        )
    if guide and _timestamps_look_uniform(guide):
        _retime_sync_guide_word_jitter(guide, wpm=155.0)
    return guide


def calculate_sync_guide(
    clean_script: str,
    visual_prompts: list[str],
    wpm: float = 155.0,
) -> list[dict]:
    """
    Calcula o tempo de entrada de cada cena baseado no texto limpo.
    Média: 155 palavras por minuto (~2.58 palavras por segundo).
    Divide o script em N blocos (N = número de prompts); cada bloco vira uma linha do guia.

    Returns:
        Lista de dicts: timestamp (ex. "00:00 - 00:15"), narration (trecho), prompt, duration_secs.
    """
    if not clean_script or not (clean_script := clean_script.strip()):
        return []
    if not visual_prompts:
        return []

    words = clean_script.split()
    total_words = len(words)
    if total_words == 0:
        return []

    num_scenes = len(visual_prompts)
    words_per_sec = wpm / 60.0
    guide = []
    current_time = 0.0
    word_idx = 0

    for i in range(num_scenes):
        start_idx = word_idx
        is_last = i == num_scenes - 1
        end_idx = total_words if is_last else start_idx + (total_words // num_scenes)
        word_idx = end_idx
        scene_words = words[start_idx:end_idx]
        scene_text = " ".join(scene_words)
        word_count = len(scene_words)
        duration = word_count / words_per_sec
        duration *= jitter_multiplier_for_row(i)
        duration = max(1.5, min(18.0, duration))
        end_time = current_time + duration

        start_str = f"{int(current_time // 60):02d}:{int(current_time % 60):02d}"
        end_str = f"{int(end_time // 60):02d}:{int(end_time % 60):02d}"

        guide.append({
            "timestamp": f"{start_str} - {end_str}",
            "narration": scene_text,
            "scene_description": "",
            "prompt": visual_prompts[i] if i < len(visual_prompts) else "",
            "video_prompt": "",
            "duration_secs": round(duration, 2),
        })
        current_time = end_time

    return guide
