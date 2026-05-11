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


def parse_picoclaw_inline_beats(raw: str) -> list[tuple[str, str]]:
    """
    Batidas PicoClaw / retenção no roteiro: cada bloco começa com `m:ss-mm:ss` na linha.
    Devolve lista de (rótulo tipo `0:00-0:07`, corpo do texto sem reestruturar).
    Espelha a lógica do Kit Viral (`parseRetentionInlineBeats` no frontend).
    """
    text = (raw or "").replace("\r\n", "\n")
    for dash in ("\u2013", "\u2014"):
        text = text.replace(dash, "-")
    lines = text.split("\n")
    head = re.compile(r"^\s*(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})\s*(.*)$")
    chunks: list[tuple[str, list[str]]] = []
    current: tuple[str, list[str]] | None = None
    for line in lines:
        m = head.match(line)
        if m:
            if current:
                chunks.append(current)
            tl = f"{m.group(1)}-{m.group(2)}"
            rest = (m.group(3) or "").strip()
            current = (tl, [rest] if rest else [])
        elif current:
            t = line.strip()
            if t:
                current[1].append(t)
    if current:
        chunks.append(current)
    out: list[tuple[str, str]] = []
    for tl, body_lines in chunks:
        body = "\n".join(body_lines).strip()
        if body:
            out.append((tl, body))
    return out


def _parse_timestamp_range_to_seconds(ts: str) -> tuple[float, float]:
    """
    Interpreta labels como '0:00 - 0:15', '00:00-00:15', '0:11-0:17.5' (segundos podem ser decimais; internamente arredondam-se a int).
    Retorna (start_sec, end_sec).
    """
    raw = (ts or "").strip()
    if not raw:
        return 0.0, 0.0
    raw = raw.replace("–", "-").replace("—", "-")
    pat = r"(\d{1,2}):(\d{1,2}(?:\.\d+)?)\s*-\s*(\d{1,2}):(\d{1,2}(?:\.\d+)?)"
    m = re.search(pat, raw)
    if not m:
        return 0.0, 0.0
    m1, s1, m2, s2 = m.group(1), m.group(2), m.group(3), m.group(4)
    start = int(m1) * 60 + round(float(s1))
    end = int(m2) * 60 + round(float(s2))
    return float(start), float(max(start, end))


def _rebase_sync_guide_timestamps_to_zero(guide: list[dict[str, Any]]) -> None:
    """Garante que a primeira cena começa em 0:00 (o LLM costuma devolver a linha a partir de ~0:05–0:10). In-place."""
    if not guide:
        return
    first_start, _ = _parse_timestamp_range_to_seconds(
        (guide[0].get("timestamp") or guide[0].get("timestamp_estimated") or "").strip()
    )
    if first_start <= 0:
        return
    for row in guide:
        ts = (row.get("timestamp") or "").strip()
        a, b = _parse_timestamp_range_to_seconds(ts)
        if b <= a:
            continue
        na, nb = a - first_start, b - first_start
        row["timestamp"] = format_mm_ss_range_from_bounds(na, nb)
        row["duration_secs"] = round(nb - na, 2)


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
    _rebase_sync_guide_timestamps_to_zero(guide)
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


def rescale_visual_scenes_timestamps_to_total_duration(
    scenes: list[dict[str, Any]],
    target_total_sec: float,
) -> list[dict[str, Any]]:
    """
    Reescala linearmente `timestamp_estimated` para cobrir [0, target_total_sec],
    preservando proporções entre intervalos (duração real do MP3 vs ~155 wpm do Motor F).

    Devolve novos dicts (cópia superficial por cena); não altera outras chaves.
    """
    if target_total_sec <= 1 or not scenes:
        return [dict(s) for s in scenes]

    bounds: list[tuple[float, float]] = []
    for row in scenes:
        ts = (row.get("timestamp_estimated") or row.get("timestamp") or "").strip()
        a, b = _parse_timestamp_range_to_seconds(ts)
        bounds.append((a, b))

    min_s = min(a for a, _ in bounds)
    max_e = max(b for _, b in bounds)
    span = max_e - min_s
    n = len(scenes)

    if span <= 0:
        chunk = target_total_sec / max(1, n)
        out: list[dict[str, Any]] = []
        for i, row in enumerate(scenes):
            r = dict(row)
            ns = round(i * chunk, 3)
            ne = round(target_total_sec if i == n - 1 else (i + 1) * chunk, 3)
            r["timestamp_estimated"] = format_mm_ss_range_from_bounds(ns, ne)
            out.append(r)
        return out

    scale = target_total_sec / span
    out_rows: list[dict[str, Any]] = []
    for row, (a, b) in zip(scenes, bounds):
        r = dict(row)
        ns = (a - min_s) * scale
        ne = (b - min_s) * scale
        r["timestamp_estimated"] = format_mm_ss_range_from_bounds(ns, ne)
        out_rows.append(r)

    return out_rows
