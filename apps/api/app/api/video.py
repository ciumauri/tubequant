"""API endpoints para geração de vídeo a partir de JSON (assíncrono)."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.models.video_generation_task import VideoGenerationTask
from app.models.video_render_stitch_task import VideoRenderStitchTask
from app.services.generated_video_storage import get_generated_video_content
from app.services.platform_settings_service import (
    get_effective_video_embed_subtitles,
    get_effective_video_render_strategy,
)
from app.video.application.use_cases.generate_video_from_json_use_case import (
    enqueue_video_generation_from_json,
)
from app.video.application.use_cases.render_stitch_service import enqueue_render_stitch_from_api
from app.video.infrastructure.runpod_client import RunPodClientError

router = APIRouter(prefix="/api/video", tags=["video"])


class SubtitleCueInput(BaseModel):
    """Timestamps relativos ao início do beat (segundos). ``text`` é alias de ``word``."""

    word: Optional[str] = Field(None, description="Fragmento mostrado na cue")
    text: Optional[str] = Field(None, description="Alias de word")
    start: float = Field(..., ge=0)
    end: float = Field(..., ge=0)

    @model_validator(mode="after")
    def end_after_start(self) -> SubtitleCueInput:
        if self.end < self.start:
            raise ValueError("end deve ser >= start em cada cue.")
        return self


class BackgroundMusicInput(BaseModel):
    """Trilha de fundo no stitch: ``sidechaincompress`` + ``amix`` (duration=first) no worker."""

    source: str = Field(..., min_length=1, description="https://, r2://…, path local ou relativo de narração.")
    volume: float = Field(0.25, ge=0.0, le=2.0, description="Ganho linear do BGM antes do ducking.")
    ducking: bool = Field(
        True,
        description="Se true, atenua o BGM quando há voz (threshold/ratio/release fixos no builder).",
    )


class RenderStitchSegmentInput(BaseModel):
    index: int = Field(..., ge=0)
    audio_path: str = Field(..., min_length=1, description="Path local ou relativo ao storage após download")
    visual_path: str = Field(..., min_length=1)
    duration_sec: float = Field(..., gt=0)
    asset_type: Literal["video", "image"] = "video"
    subtitle_text: Optional[str] = Field(
        None,
        description="Fallback: uma cue estática [0, duration_sec]. Ignorado se ``cues`` tiver entradas válidas.",
    )
    cues: Optional[List[SubtitleCueInput]] = Field(
        None,
        description="Legendas dinâmicas (várias cues no .srt deste beat); tem prioridade sobre subtitle_text.",
    )
    audio_start_sec: float = Field(
        0.0,
        ge=0,
        description="Início (s) na faixa de áudio partilhada; fatia [start, start+duration_sec) para este beat.",
    )


class RenderStitchRequest(BaseModel):
    segments: List[RenderStitchSegmentInput] = Field(..., min_length=1)
    failed_indices: List[int] = Field(default_factory=list)
    allow_partial_render: bool = Field(
        False,
        description="Se true, omite beats em failed_indices no FFmpeg; senão o servidor recusa o job.",
    )
    burn_subtitles: bool = Field(
        True,
        description="Se true e houver subtitle_text ou cues por beat, gera .srt e burn-in no FFmpeg.",
    )
    subtitle_style: str = Field(
        "subtitle",
        description="Preset de legenda: subtitle (base), viral (centro/amarelo), impact (inferior/grande).",
    )
    background_music: Optional[BackgroundMusicInput] = Field(
        None,
        description="Trilha de fundo com ducking opcional (mix final no FFmpeg).",
    )
    project_id: Optional[str] = Field(None)
    output_format: str = Field("mp4")
    resolution: str = Field("1080x1920", description='Alvo final, ex.: "1080x1920"')


class RenderStitchEnqueueResponse(BaseModel):
    task_id: str
    status_url: str


class RenderStitchStatusResponse(BaseModel):
    task_id: str
    status: str
    progress: int = 0
    current_step: Optional[str] = None
    result_video_path: Optional[str] = None
    download_url: Optional[str] = None
    error_message: Optional[str] = None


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


@router.post("/render-stitch", response_model=RenderStitchEnqueueResponse, status_code=status.HTTP_202_ACCEPTED)
def post_render_stitch(
    req: RenderStitchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Enfileira colagem FFmpeg por beat (áudio medido + visual).
    Integridade: ``failed_indices`` não vazio exige ``allow_partial_render=true``.
    """
    try:
        body = req.model_dump()
        result = enqueue_render_stitch_from_api(db, user_id=str(current_user.id), body=body)
        return RenderStitchEnqueueResponse(task_id=result.task_id, status_url=result.status_url)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))


@router.get("/render-stitch-status/{task_id}", response_model=RenderStitchStatusResponse)
def get_render_stitch_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Polling do job de stitch (mesmo modelo mental que narração / generate-from-json)."""
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="task_id inválido.")

    task = (
        db.query(VideoRenderStitchTask)
        .filter(VideoRenderStitchTask.id == task_uuid, VideoRenderStitchTask.user_id == current_user.id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tarefa não encontrada.")

    download_url = None
    if task.status == "completed" and task.result_video_path:
        vid = task.result_video_path.replace("\\", "/").split("/")[-1]
        download_url = f"/api/video/generated-video/{vid}"

    return RenderStitchStatusResponse(
        task_id=str(task.id),
        status=task.status,
        progress=int(task.progress or 0),
        current_step=task.current_step,
        result_video_path=task.result_video_path,
        download_url=download_url,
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

