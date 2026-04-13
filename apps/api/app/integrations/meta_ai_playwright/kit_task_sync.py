"""Actualiza ``ImageGenerationTask`` quando o Kit Viral dispara Meta AI via Celery."""

from __future__ import annotations

import logging
import uuid

from app.core.database import SessionLocal
from app.models.image_generation_task import ImageGenerationTask

logger = logging.getLogger("meta_ai.celery")


def sync_meta_ai_kit_task(
    kit_task_id: str | None,
    user_id: str,
    *,
    mark_processing: bool = False,
    ok: bool = False,
    storage_id: str | None = None,
    erro_codigo: str | None = None,
    err_detail: str | None = None,
    is_video: bool = False,
) -> None:
    if not (kit_task_id or "").strip():
        return
    try:
        tid = uuid.UUID((kit_task_id or "").strip())
        uid = uuid.UUID((user_id or "").strip())
    except ValueError:
        logger.warning("meta_ai kit_task: id inválido task=%s user=%s", kit_task_id, user_id)
        return

    db = SessionLocal()
    try:
        task = (
            db.query(ImageGenerationTask)
            .filter(ImageGenerationTask.id == tid, ImageGenerationTask.user_id == uid)
            .first()
        )
        if not task:
            return
        if mark_processing:
            task.status = "processing"
            task.progress = 10
            task.current_step = "Meta AI (Playwright)…"
            db.commit()
            return

        if ok and (storage_id or "").strip():
            sid = storage_id.strip()
            task.status = "completed"
            task.progress = 100
            task.current_step = "Concluído"
            if is_video:
                task.result_image_url = None
                task.result_download_url = f"/api/video/generated-video/{sid}"
            else:
                u = f"/api/llm/generated-image/{sid}"
                task.result_image_url = u
                task.result_download_url = u
            task.result_metadata = {"provider": "meta_ai", "media": "video" if is_video else "image"}
            task.error_message = None
        else:
            task.status = "failed"
            parts = [erro_codigo or "meta_ai_failed"]
            if err_detail:
                parts.append(str(err_detail)[:1500])
            task.error_message = ": ".join(parts)[:2000]
        db.commit()
    finally:
        db.close()
