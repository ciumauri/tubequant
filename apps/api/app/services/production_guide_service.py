"""
Guia de produção: orquestra cenas por frase + prompts B-Roll (Motor F).
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from app.services.scene_engine import (
    build_dynamic_scenes_from_sentences,
    format_mmss_range,
    generate_broll_prompts_batched,
    generate_broll_prompts_parallel,
    merge_short_sentences,
    resolve_batch_chunk_size,
    resolve_max_scenes,
    resolve_max_workers,
    resolve_parallel,
    resolve_wpm,
    split_into_sentences,
)

logger = logging.getLogger(__name__)


def prepare_sentences_from_script(script_text: str, max_scenes: Optional[int] = None) -> List[str]:
    """Tokenização por frase + merge de fragmentos curtos + teto de cenas."""
    cap = resolve_max_scenes(max_scenes)
    sents = split_into_sentences(script_text)
    sents = merge_short_sentences(sents)
    if len(sents) > cap:
        logger.warning("Cenas truncadas: %s → %s frases", len(sents), cap)
        sents = sents[:cap]
    return sents


def build_sentence_timeline_from_sentences(
    sentences: List[str],
    *,
    wpm: float = 155.0,
) -> List[Dict[str, Any]]:
    """Timeline a partir de frases já preparadas (evita re-tokenizar)."""
    dyn = build_dynamic_scenes_from_sentences(sentences, wpm=wpm)
    out: List[Dict[str, Any]] = []
    for ds in dyn:
        out.append(
            {
                "start_sec": ds.start_sec,
                "end_sec": ds.end_sec,
                "narration": ds.narration,
                "duration_sec": round(ds.duration_sec, 2),
                "timestamp_estimated": format_mmss_range(ds.start_sec, ds.end_sec),
            }
        )
    return out


def build_sentence_timeline(
    script_text: str,
    *,
    wpm: float = 155.0,
    max_scenes: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Retorna lista de dicts com start_sec, end_sec, narration, duration_sec, timestamp_estimated.
    """
    sentences = prepare_sentences_from_script(script_text, max_scenes=max_scenes)
    return build_sentence_timeline_from_sentences(sentences, wpm=wpm)


def generate_visual_scenes_payload(
    sentences: List[str],
    timeline: List[Dict[str, Any]],
    generate_fn: Callable[[str], str],
    *,
    parallel: bool = True,
    max_workers: int = 5,
    batch_chunk_size: Optional[int] = None,
) -> List[Dict[str, str]]:
    """
    Gera scene_prompt_en por frase e alinha com timeline (mesma ordem).

    Modo default: lotes (várias frases por chamada LLM) — muito mais rápido.
    batch_chunk_size=0 ou env VISUAL_SCENE_BATCH_CHUNK=0: legado, uma chamada por frase.

    Returns:
        Lista de dicts: timestamp_estimated, audio_segment (narração literal), scene_description_pt, scene_prompt_en
    """
    if not sentences:
        return []
    bc = resolve_batch_chunk_size(batch_chunk_size)
    if bc <= 0:
        if parallel:
            pairs = generate_broll_prompts_parallel(
                sentences, generate_fn, max_workers=max_workers
            )
        else:
            from app.services.scene_engine import generate_broll_prompts_sequential

            pairs = generate_broll_prompts_sequential(sentences, generate_fn)
    else:
        chunk_workers = max(1, min(max_workers, 6))
        pairs = generate_broll_prompts_batched(
            sentences,
            generate_fn,
            chunk_size=bc,
            max_chunk_workers=chunk_workers,
        )

    rows: List[Dict[str, str]] = []
    for i, sent in enumerate(sentences):
        ts = timeline[i]["timestamp_estimated"] if i < len(timeline) else "0:00 - 0:05"
        pe, dpt = pairs[i] if i < len(pairs) else ("", "")
        rows.append(
            {
                "timestamp_estimated": ts,
                "audio_segment": sent,
                "scene_description_pt": dpt or "",
                "scene_prompt_en": pe or "—",
            }
        )
    return rows


def run_sentence_level_visual_pipeline(
    script_text: str,
    generate_fn: Callable[[str], str],
    *,
    wpm: Optional[float] = None,
    parallel: Optional[bool] = None,
    max_workers: Optional[int] = None,
    max_scenes: Optional[int] = None,
    batch_chunk: Optional[int] = None,
) -> List[Dict[str, str]]:
    """
    Pipeline completo: frases → timeline → prompts B-Roll.
    Valores None usam env (WPM, paralelismo, workers, teto de cenas, tamanho do lote LLM).
    """
    wpm_f = resolve_wpm(wpm)
    parallel_f = resolve_parallel(parallel)
    workers_f = resolve_max_workers(max_workers)

    sentences = prepare_sentences_from_script(script_text, max_scenes=max_scenes)
    if not sentences:
        return []
    timeline = build_sentence_timeline_from_sentences(sentences, wpm=wpm_f)
    return generate_visual_scenes_payload(
        sentences,
        timeline,
        generate_fn,
        parallel=parallel_f,
        max_workers=workers_f,
        batch_chunk_size=batch_chunk,
    )
