"""
API: pipeline de modelagem 1:1 (Map-Reduce) a partir de transcrição com timestamps.
"""

from __future__ import annotations

from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.script_modeling.domain.entities import TranscriptSegment
from app.script_modeling.infrastructure.transcript_parser import parse_whisper_like_segments
from app.script_modeling.use_cases.model_video_pipeline import MirrorModelingPipeline

from app.api.dependencies import get_current_user

router = APIRouter(prefix="/api/script-modeling", tags=["script-modeling"])


class TranscriptSegmentIn(BaseModel):
    start: float = Field(..., description="Segundo inicial")
    end: float = Field(..., description="Segundo final")
    text: str = Field(..., description="Texto falado neste trecho")


class MirrorModelingRequest(BaseModel):
    """Transcrição do outlier (ex.: Whisper) + tema do vídeo do usuário."""

    segments: List[TranscriptSegmentIn] = Field(..., min_length=1)
    niche: str = Field(..., min_length=1)
    subniche: str = Field(..., min_length=1)
    topic: str = Field(..., min_length=1)
    idea_description: Optional[str] = None
    hook_style: Optional[str] = Field(
        None,
        description="Estilo de gancho do dashboard (contra_intuitivo, resultado_negativo, etc.).",
    )
    cta_style: Optional[str] = Field(
        None,
        description="Estilo de CTA para o encerramento (desafio, comunidade, proximo_video, validacao_tribo).",
    )
    interval_seconds: float = Field(120.0, ge=30.0, le=600.0, description="Janela temporal por chunk (s)")
    density_tolerance: float = Field(0.15, ge=0.05, le=0.4)
    max_retries_per_chunk: int = Field(2, ge=0, le=5)
    provider: Optional[str] = None
    model: Optional[str] = None
    output_language: Optional[str] = Field(
        None,
        description="Idioma de saída (pt-br, en, es, …). Omitir = inglês (padrão internacional).",
    )


class ChunkOut(BaseModel):
    sequence_index: int
    start_sec: float
    end_sec: float
    word_count_orig: int
    word_count_gen: Optional[int] = None
    attempts: int
    is_validated: bool


class MirrorModelingResponse(BaseModel):
    final_script: str
    total_duration_sec: float
    original_wpm: float
    target_word_count: int
    final_word_count: int
    status: str
    warnings: List[str]
    chunks: List[ChunkOut]


@router.post("/mirror", response_model=MirrorModelingResponse)
def run_mirror_modeling(
    body: MirrorModelingRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Any:
    """
    Executa o pipeline completo (várias chamadas LLM — pode demorar em vídeos longos).

    Recomendação: chamar de worker/job assíncrono no futuro; por ora é síncrono.
    """
    raw = [s.model_dump() for s in body.segments]
    parsed = parse_whisper_like_segments(raw)
    if not parsed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhum segmento de transcrição válido.",
        )

    pipeline = MirrorModelingPipeline(
        interval_seconds=body.interval_seconds,
        density_tolerance=body.density_tolerance,
        max_retries_per_chunk=body.max_retries_per_chunk,
    )
    result = pipeline.run(
        db,
        str(current_user.id),
        parsed,
        niche=body.niche,
        subniche=body.subniche,
        topic=body.topic,
        idea_description=body.idea_description,
        hook_style=body.hook_style,
        cta_style=body.cta_style,
        provider=body.provider,
        model=body.model,
        output_language=body.output_language,
    )

    chunks_out = [
        ChunkOut(
            sequence_index=c.sequence_index,
            start_sec=c.start_sec,
            end_sec=c.end_sec,
            word_count_orig=c.word_count_orig,
            word_count_gen=c.word_count_gen,
            attempts=c.attempts,
            is_validated=c.is_validated,
        )
        for c in result.chunks
    ]

    return MirrorModelingResponse(
        final_script=result.final_script,
        total_duration_sec=result.total_duration_sec,
        original_wpm=result.original_wpm,
        target_word_count=result.target_word_count,
        final_word_count=result.final_word_count,
        status=result.status,
        warnings=result.warnings,
        chunks=chunks_out,
    )
