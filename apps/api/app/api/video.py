"""API endpoints para geração de vídeo a partir de JSON (assíncrono)."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.models.video_generation_task import VideoGenerationTask
from app.services.generated_video_storage import get_generated_video_content
from app.services.platform_settings_service import (
    get_effective_video_embed_subtitles,
    get_effective_video_render_strategy,
)
from app.video.application.use_cases.generate_video_from_json_use_case import (
    enqueue_video_generation_from_json,
)
from app.video.infrastructure.runpod_client import RunPodClientError

router = APIRouter(prefix="/api/video", tags=["video"])


class VideoGenerateFromJsonRequest(BaseModel):
    config: List[Dict[str, Any]] = Field(..., description="Lista de grupos (JSON) conforme docs/VIDEO_GENERATION_JSON.md")
    project_id: Optional[str] = Field(None, description="Agrupador opcional para storage (R2 prefix).")
    narration_path: Optional[str] = Field(None, description="Path relativo da narração no storage/audio (ex.: narration_async_xxx.mp3). Worker lê no backend.")
    subtitles_paragraphs: Optional[List[str]] = Field(
        None,
        description="Parágrafos do roteiro para gerar legenda .srt (opcional).",
    )


class VideoGenerateFromJsonResponse(BaseModel):
    task_id: str
    status_url: str


class VideoTaskStatusResponse(BaseModel):
    task_id: str
    status: str
    progress: int = 0
    current_step: Optional[str] = None
    output_files: Optional[List[str]] = None
    error_message: Optional[str] = None


class EffectiveVideoRenderStrategyResponse(BaseModel):
    """Mesmas chaves que o admin; o worker aplica em generate-from-json."""

    video_render_strategy: str
    embed_subtitles: bool


@router.get("/effective-render-strategy", response_model=EffectiveVideoRenderStrategyResponse)
def get_effective_render_strategy(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permite ao Kit Viral alinhar validação (previews vs. stock) com o que o backend vai usar."""
    strategy = get_effective_video_render_strategy(db)
    embed = get_effective_video_embed_subtitles(db)
    return EffectiveVideoRenderStrategyResponse(
        video_render_strategy=strategy.value,
        embed_subtitles=embed,
    )


@router.post("/generate-from-json", response_model=VideoGenerateFromJsonResponse, status_code=status.HTTP_202_ACCEPTED)
def generate_from_json(
    req: VideoGenerateFromJsonRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        result = enqueue_video_generation_from_json(
            db,
            user_id=str(current_user.id),
            config=req.config,
            project_id=req.project_id,
            narration_path=req.narration_path if (req.narration_path or "").strip() else None,
            subtitles_paragraphs=req.subtitles_paragraphs or None,
        )
        return VideoGenerateFromJsonResponse(task_id=result.task_id, status_url=result.status_url)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except RunPodClientError as rpe:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(rpe))


@router.get("/generation-status/{task_id}", response_model=VideoTaskStatusResponse)
def get_generation_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="task_id inválido.")

    task = (
        db.query(VideoGenerationTask)
        .filter(VideoGenerationTask.id == task_uuid, VideoGenerationTask.user_id == current_user.id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tarefa não encontrada.")

    return VideoTaskStatusResponse(
        task_id=str(task.id),
        status=task.status,
        progress=int(task.progress or 0),
        current_step=task.current_step,
        output_files=task.output_files,
        error_message=task.error_message,
    )


@router.get("/generated-video/{video_id}")
def download_generated_video(
    video_id: str,
    current_user: User = Depends(get_current_user),
):
    """
    Download de vídeo gerado e salvo no storage (R2 ou filesystem).
    Requer autenticação; só retorna arquivos do próprio usuário.
    """
    result = get_generated_video_content(video_id, current_user.id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vídeo não encontrado.")
    content, media_type = result
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{video_id}"',
            "Cache-Control": "private, max-age=86400",
        },
    )

