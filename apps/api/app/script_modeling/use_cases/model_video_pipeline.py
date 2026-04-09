"""
Orquestrador Map-Reduce: segmentar → modelar por chunk → validar → montar.
"""

from __future__ import annotations

import logging
from typing import List, Optional

from sqlalchemy.orm import Session

from app.script_modeling.domain.entities import ModelingJobResult, TimeChunk, TranscriptSegment
from app.script_modeling.domain.pacing import (
    compute_wpm,
    count_words,
    duration_minutes_from_sec,
)
from app.script_modeling.infrastructure import llm_mirror_adapter
from app.script_modeling.infrastructure.transcript_parser import segments_total_duration
from app.script_modeling.use_cases.assembler import assemble_final_script
from app.script_modeling.use_cases.segmenter import segment_by_time
from app.script_modeling.use_cases.validator import validate_modeling_density

logger = logging.getLogger(__name__)


def _tail_for_context(text: str, max_chars: int = 400) -> str:
    t = (text or "").strip()
    if len(t) <= max_chars:
        return t
    return t[-max_chars:]


class MirrorModelingPipeline:
    """
    Pipeline de modelagem 1:1 por janelas temporais.

    Uso típico: transcrição do vídeo outlier (segmentos com start/end/text) + tema do usuário.
    """

    def __init__(
        self,
        *,
        interval_seconds: float = 120.0,
        density_tolerance: float = 0.15,
        max_retries_per_chunk: int = 2,
        word_margin: int = 20,
    ):
        self.interval_seconds = interval_seconds
        self.density_tolerance = density_tolerance
        self.max_retries_per_chunk = max_retries_per_chunk
        self.word_margin = word_margin

    def run(
        self,
        db: Session,
        user_id: str,
        segments: List[TranscriptSegment],
        *,
        niche: str,
        subniche: str,
        topic: str,
        idea_description: Optional[str] = None,
        hook_style: Optional[str] = None,
        cta_style: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        output_language: str | None = None,
    ) -> ModelingJobResult:
        warnings: List[str] = []
        if not segments:
            return ModelingJobResult(
                final_script="",
                total_duration_sec=0.0,
                original_wpm=0.0,
                target_word_count=0,
                final_word_count=0,
                chunks=[],
                warnings=["Transcrição vazia."],
                status="FAILED",
            )

        total_dur_sec = segments_total_duration(segments)
        full_text = " ".join((s.text or "").strip() for s in segments)
        total_words = count_words(full_text)
        wpm = compute_wpm(total_words, duration_minutes_from_sec(total_dur_sec))

        chunks = segment_by_time(segments, self.interval_seconds)
        if not chunks:
            return ModelingJobResult(
                final_script="",
                total_duration_sec=total_dur_sec,
                original_wpm=wpm,
                target_word_count=total_words,
                final_word_count=0,
                chunks=[],
                warnings=["Nenhum chunk gerado."],
                status="FAILED",
            )

        context_tail: Optional[str] = None
        last_idx = len(chunks) - 1

        for chunk_pos, ch in enumerate(chunks):
            target_w = max(1, ch.word_count_orig)
            seg_minutes = max(
                0.1,
                (ch.end_sec - ch.start_sec) / 60.0,
            )
            modeled = ""
            ch.is_validated = False
            max_tries = 1 + self.max_retries_per_chunk  # 1 modelagem + N expansões

            for attempt in range(1, max_tries + 1):
                ch.attempts = attempt
                try:
                    if attempt == 1:
                        modeled = llm_mirror_adapter.model_chunk(
                            db=db,
                            user_id=user_id,
                            chunk_text=ch.original_text,
                            target_words=target_w,
                            word_margin=self.word_margin,
                            niche=niche,
                            subniche=subniche,
                            topic=topic,
                            idea_description=idea_description,
                            context_tail=context_tail,
                            segment_minutes=seg_minutes,
                            hook_style=hook_style,
                            cta_style=cta_style,
                            is_first_chunk=(chunk_pos == 0),
                            is_last_chunk=(chunk_pos == last_idx),
                            provider=provider,
                            model=model,
                            output_language=output_language,
                        )
                    else:
                        modeled = llm_mirror_adapter.expand_chunk(
                            db=db,
                            user_id=user_id,
                            draft=modeled,
                            original_count=target_w,
                            target_words=target_w,
                            segment_minutes=seg_minutes,
                            niche=niche,
                            subniche=subniche,
                            provider=provider,
                            model=model,
                            output_language=output_language,
                        )
                except Exception as exc:  # noqa: BLE001
                    logger.exception("Chunk %s LLM error: %s", ch.sequence_index, exc)
                    warnings.append(f"Chunk {ch.sequence_index}: {exc}")
                    break

                valid, msg = validate_modeling_density(
                    ch.original_text,
                    modeled,
                    tolerance=self.density_tolerance,
                )
                if valid:
                    ch.is_validated = True
                    break
                warnings.append(f"Chunk {ch.sequence_index} tentativa {attempt}: {msg}")
                if attempt == max_tries:
                    ch.is_validated = bool(modeled.strip())
                    warnings.append(
                        f"Chunk {ch.sequence_index}: densidade abaixo do ideal após {attempt} tentativas; revisar manualmente."
                    )

            ch.modeled_text = modeled
            ch.word_count_gen = count_words(modeled)
            if not ch.is_validated and modeled.strip():
                ch.is_validated = True
            context_tail = _tail_for_context(modeled)

        final_script, asm_status = assemble_final_script(
            chunks,
            target_word_count=total_words,
            tolerance_final=0.10,
            output_language=output_language,
        )
        final_wc = count_words(final_script)

        status = "SUCCESS"
        if asm_status == "WARNING":
            status = "WARNING"
            warnings.append(
                f"Roteiro final com {final_wc} palavras; original ~{total_words}. Revisar densidade."
            )

        return ModelingJobResult(
            final_script=final_script,
            total_duration_sec=total_dur_sec,
            original_wpm=round(wpm, 2),
            target_word_count=total_words,
            final_word_count=final_wc,
            chunks=chunks,
            warnings=warnings,
            status=status,
        )
