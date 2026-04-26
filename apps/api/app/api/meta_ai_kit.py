"""Endpoints autenticados para o Kit Viral: Meta AI (Celery + polling em image_generation_tasks)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings as app_settings
from app.core.database import get_db
from app.integrations.meta_ai_playwright.celery_worker import (
    meta_ai_generate_image_task,
    meta_ai_generate_scene_task,
    meta_ai_generate_video_task,
)
from app.integrations.meta_ai_playwright.factory import get_meta_ai_generation_port
from app.integrations.meta_ai_playwright.storage_state_init import prepare_meta_ai_storage_state_path
from app.models.image_generation_task import ImageGenerationTask
from app.models.user import User
from app.services.platform_settings_service import (
    get_effective_meta_ai_playwright_enabled,
    get_effective_meta_ai_storage_state_path,
)

router = APIRouter(prefix="/api/meta-ai/kit", tags=["meta-ai-kit"])


class MetaAiKitAvailabilityResponse(BaseModel):
    """available: API/worker pode gerar agora. feature_enabled: toggle Admin/env ligado (UI do Kit pode mostrar Meta)."""

    available: bool
    feature_enabled: bool
    erro_codigo: str | None = None


def _meta_ai_kit_availability_payload(db: Session) -> MetaAiKitAvailabilityResponse:
    feature_enabled = get_effective_meta_ai_playwright_enabled(db)
    if not feature_enabled:
        return MetaAiKitAvailabilityResponse(
            available=False,
            feature_enabled=False,
            erro_codigo="meta_ai_disabled",
        )
    configured = (get_effective_meta_ai_storage_state_path(db) or "").strip()
    _resolved, err = prepare_meta_ai_storage_state_path(
        configured_path=configured,
        settings=app_settings,
    )
    available = err is None
    return MetaAiKitAvailabilityResponse(
        available=available,
        feature_enabled=True,
        erro_codigo=err,
    )


@router.get("/availability", response_model=MetaAiKitAvailabilityResponse)
def meta_ai_kit_availability(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    del current_user  # autenticado; disponibilidade é global à plataforma (env + platform_settings)
    return _meta_ai_kit_availability_payload(db)


class MetaAiKitGenerateImageBody(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=8000)
    aspect_ratio: Optional[Literal["16:9", "9:16", "1:1"]] = None
    project_id: Optional[str] = Field(None, max_length=200)
    timeout_s: float = Field(480.0, ge=60.0, le=900.0)


class MetaAiKitGenerateSceneBody(BaseModel):
    """Imagem + vídeo na mesma sessão Playwright (anexa o frame gerado ao pedido de vídeo)."""

    prompt: str = Field(..., min_length=1, max_length=8000)
    video_prompt: Optional[str] = Field(
        None,
        max_length=8000,
        description="Movimento / estilo do clip; vazio = prompt interno de movimento suave.",
    )
    aspect_ratio: Optional[Literal["16:9", "9:16", "1:1"]] = None
    project_id: Optional[str] = Field(None, max_length=200)
    image_timeout_s: float = Field(480.0, ge=60.0, le=900.0)
    video_timeout_s: float = Field(600.0, ge=120.0, le=1200.0)


class MetaAiKitGenerateVideoBody(BaseModel):
    """Vídeo Meta: usar ``source_image_id`` para animar imagem já gerada (mantém proporção do frame)."""

    prompt: str = Field(default="", max_length=8000)
    aspect_ratio: Optional[Literal["16:9", "9:16", "1:1"]] = None
    project_id: Optional[str] = Field(None, max_length=200)
    timeout_s: float = Field(600.0, ge=120.0, le=1200.0)
    source_image_id: Optional[str] = Field(
        None,
        max_length=500,
        description="ID no storage (ex. uuid_scene_abc.jpg) da imagem da cena a animar.",
    )

    @model_validator(mode="after")
    def _prompt_or_source_image(self):
        has_p = bool((self.prompt or "").strip())
        has_i = bool((self.source_image_id or "").strip())
        if not has_p and not has_i:
            raise ValueError(
                "Forneça prompt e/ou source_image_id (imagem já gerada no Kit para animar)."
            )
        return self


class MetaAiKitEnqueueResponse(BaseModel):
    task_id: str
    status_url: str


def _require_meta_ai_port(db: Session):
    port = get_meta_ai_generation_port(db=db)
    if not port.disponivel():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Meta AI não está disponível (feature desligada ou não foi possível criar/ler storage_state).",
        )
    return port


def _dt_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _fail_stale_meta_ai_kit_tasks(db: Session, user_id: uuid.UUID) -> int:
    """
    Marca como falha tarefas Meta do Kit presas em pending/processing (worker parado, Redis sem
    consumidor, reinício do contentor). Sem isto o utilizador fica com 409 para sempre.
    """
    now = datetime.now(timezone.utc)
    pend_age = max(60, int(app_settings.meta_ai_kit_stale_pending_seconds))
    proc_age = int(app_settings.meta_ai_kit_stale_processing_seconds)
    if proc_age <= 0:
        proc_age = int(app_settings.meta_ai_video_time_limit_seconds) + 600
    proc_age = max(600, proc_age)

    pend_before = now - timedelta(seconds=pend_age)
    proc_before = now - timedelta(seconds=proc_age)
    msg = (
        "Tarefa expirada: o worker Meta AI não concluiu a tempo (verifique meta_ai_worker, Redis e fila). "
        "Pode gerar novamente."
    )

    rows = (
        db.query(ImageGenerationTask)
        .filter(
            ImageGenerationTask.user_id == user_id,
            ImageGenerationTask.task_type.in_(
                ["meta_ai_image", "meta_ai_video", "meta_ai_scene"]
            ),
            ImageGenerationTask.status.in_(["pending", "processing"]),
        )
        .all()
    )
    changed = 0
    for t in rows:
        if t.status == "pending":
            ref = _dt_utc(t.created_at)
            if ref is None or ref < pend_before:
                t.status = "failed"
                t.error_message = msg
                t.progress = 0
                changed += 1
        else:
            ref = _dt_utc(t.updated_at) or _dt_utc(t.created_at)
            if ref is None or ref < proc_before:
                t.status = "failed"
                t.error_message = msg
                changed += 1
    if changed:
        db.commit()
    return changed


def _assert_meta_ai_kit_slot_free(db: Session, user_id: uuid.UUID) -> None:
    """Uma sessão Meta = um feed partilhado; duas tarefas em fila ao mesmo tempo misturam resultados."""
    _fail_stale_meta_ai_kit_tasks(db, user_id)
    inflight = (
        db.query(ImageGenerationTask)
        .filter(
            ImageGenerationTask.user_id == user_id,
            ImageGenerationTask.task_type.in_(
                ["meta_ai_image", "meta_ai_video", "meta_ai_scene"]
            ),
            ImageGenerationTask.status.in_(["pending", "processing"]),
        )
        .first()
    )
    if inflight is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Já existe uma geração Meta AI em curso (imagem ou vídeo). Aguarde concluir antes "
                "de iniciar outra — pedidos em paralelo no mesmo feed misturam ou perdem clips."
            ),
        )


@router.post("/generate-image", response_model=MetaAiKitEnqueueResponse)
def meta_ai_kit_generate_image(
    body: MetaAiKitGenerateImageBody,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_meta_ai_port(db)
    _assert_meta_ai_kit_slot_free(db, current_user.id)
    task = ImageGenerationTask(
        user_id=current_user.id,
        task_type="meta_ai_image",
        status="pending",
        progress=0,
        current_step="Na fila (Meta AI)…",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    meta_ai_generate_image_task.delay(
        prompt=body.prompt.strip(),
        user_id=str(current_user.id),
        aspect_ratio=body.aspect_ratio,
        project_id=(body.project_id or "").strip() or None,
        timeout_s=body.timeout_s,
        reference_paths=None,
        kit_image_task_id=str(task.id),
    )
    return MetaAiKitEnqueueResponse(
        task_id=str(task.id),
        status_url=f"/api/llm/image-task-status/{task.id}",
    )


@router.post("/generate-scene", response_model=MetaAiKitEnqueueResponse)
def meta_ai_kit_generate_scene(
    body: MetaAiKitGenerateSceneBody,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_meta_ai_port(db)
    _assert_meta_ai_kit_slot_free(db, current_user.id)
    task = ImageGenerationTask(
        user_id=current_user.id,
        task_type="meta_ai_scene",
        status="pending",
        progress=0,
        current_step="Na fila (Meta AI cena: imagem + vídeo)…",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    meta_ai_generate_scene_task.delay(
        prompt=body.prompt.strip(),
        user_id=str(current_user.id),
        video_prompt=(body.video_prompt or "").strip() or None,
        aspect_ratio=body.aspect_ratio,
        project_id=(body.project_id or "").strip() or None,
        image_timeout_s=body.image_timeout_s,
        video_timeout_s=body.video_timeout_s,
        kit_image_task_id=str(task.id),
    )
    return MetaAiKitEnqueueResponse(
        task_id=str(task.id),
        status_url=f"/api/llm/image-task-status/{task.id}",
    )


@router.post("/generate-video", response_model=MetaAiKitEnqueueResponse)
def meta_ai_kit_generate_video(
    body: MetaAiKitGenerateVideoBody,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_meta_ai_port(db)
    _assert_meta_ai_kit_slot_free(db, current_user.id)
    task = ImageGenerationTask(
        user_id=current_user.id,
        task_type="meta_ai_video",
        status="pending",
        progress=0,
        current_step="Na fila (Meta AI vídeo)…",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    meta_ai_generate_video_task.delay(
        prompt=(body.prompt or "").strip(),
        user_id=str(current_user.id),
        aspect_ratio=body.aspect_ratio,
        project_id=(body.project_id or "").strip() or None,
        timeout_s=body.timeout_s,
        reference_paths=None,
        reference_storage_image_id=(body.source_image_id or "").strip() or None,
        kit_image_task_id=str(task.id),
    )
    return MetaAiKitEnqueueResponse(
        task_id=str(task.id),
        status_url=f"/api/llm/image-task-status/{task.id}",
    )
