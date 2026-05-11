"""
Orquestração do job de stitch: prep → download → build FFmpeg → execute → upload → BD.

O worker Celery chama ``execute_render_stitch_job``; a implementação completa de FFmpeg vive no builder.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import uuid
from dataclasses import dataclass
import tempfile
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.video_render_stitch_task import VideoRenderStitchTask
from app.schemas.render import recipe_from_request_payload, effective_segments_for_stitch
from app.services.generated_video_storage import save_generated_video_from_path, storage_available
from app.video.application.services.ffmpeg_recipe_builder import FFmpegRecipeBuilder
from app.video.application.services.render_asset_fetcher import fetch_bgm, stage_segments_for_render
from app.video.application.services.subtitle_generator import write_beat_srts_for_segments

logger = logging.getLogger(__name__)

_RENDER_TIMEOUT_SEC = int(os.environ.get("RENDER_STITCH_TIMEOUT_SECONDS", "7200"))


@dataclass(frozen=True)
class EnqueueRenderStitchResult:
    task_id: str
    status_url: str


class RenderStitchService:
    """Ciclo de vida local do stitch (preparação + subprocess); uploads/cleanup completos virão depois."""

    def __init__(self, *, recipe_builder: Optional[FFmpegRecipeBuilder] = None) -> None:
        self._builder = recipe_builder or FFmpegRecipeBuilder()

    def enqueue(
        self,
        db: Session,
        *,
        user_id: str,
        request_payload: Dict[str, Any],
    ) -> EnqueueRenderStitchResult:
        """Persiste tarefa ``pending`` e enfileira Celery."""
        try:
            from app.video.worker import video_tasks as vt
        except ModuleNotFoundError as e:
            missing = getattr(e, "name", None) or "dependência"
            raise RuntimeError(
                f"Worker de stitch não disponível ({missing}). Confirme Celery/redis no ambiente."
            ) from e

        task = VideoRenderStitchTask(
            id=uuid.uuid4(),
            user_id=uuid.UUID(user_id),
            project_id=(request_payload.get("project_id") or None),
            status="pending",
            progress=0,
            current_step="Na fila",
            request_payload_json=json.dumps(request_payload, ensure_ascii=False),
        )
        db.add(task)
        db.commit()
        db.refresh(task)

        vt.render_stitch_task.delay(str(task.id), user_id)
        return EnqueueRenderStitchResult(
            task_id=str(task.id),
            status_url=f"/api/video/render-stitch-status/{task.id}",
        )


def execute_render_stitch_job(task_id: str, user_id: str) -> None:
    """
    Entry point do worker: staging de assets → FFmpeg (filter_complex + upload).

    Estados típicos: Downloading assets → Rendering → Uploading.
    """
    from app.core.database import SessionLocal

    db = SessionLocal()
    try:
        tid = uuid.UUID(task_id)
        uid = uuid.UUID(user_id)
        task = (
            db.query(VideoRenderStitchTask)
            .filter(VideoRenderStitchTask.id == tid, VideoRenderStitchTask.user_id == uid)
            .first()
        )
        if not task:
            logger.warning("VideoRenderStitchTask não encontrada: %s", task_id)
            return

        if not task.request_payload_json:
            task.status = "failed"
            task.error_message = "request_payload_json ausente."
            task.progress = 100
            db.commit()
            return

        payload = json.loads(task.request_payload_json)
        recipe = recipe_from_request_payload(task_id, payload)
        failed_indices: List[int] = list(payload.get("failed_indices") or [])
        try:
            segments = effective_segments_for_stitch(recipe, failed_indices or None)
        except ValueError as ve:
            task.status = "failed"
            task.error_message = str(ve)
            task.progress = 100
            db.commit()
            return

        if not shutil.which("ffmpeg"):
            task.status = "failed"
            task.progress = 100
            task.current_step = "Falhou"
            task.error_message = "ffmpeg não encontrado no PATH do worker."
            db.commit()
            return

        if not storage_available():
            task.status = "failed"
            task.progress = 100
            task.current_step = "Falhou"
            task.error_message = (
                "Storage de vídeo não configurado (GENERATED_VIDEOS_STORAGE_PATH ou R2)."
            )
            db.commit()
            return

        task.status = "processing"
        task.progress = 8
        task.current_step = "Downloading assets"
        db.commit()

        work_root = tempfile.mkdtemp(prefix=f"stitch-{task_id}-")
        out_tmp = os.path.abspath(f"/tmp/render-stitch-{task_id}.mp4")
        builder = FFmpegRecipeBuilder()

        try:
            try:
                staged = stage_segments_for_render(segments, work_root, user_id=user_id)
            except ValueError as ve:
                task.status = "failed"
                task.progress = 100
                task.current_step = "Falhou"
                task.error_message = str(ve)[:2000]
                db.commit()
                return

            bgm_local: Optional[str] = None
            if recipe.background_music and recipe.background_music.source.strip():
                try:
                    bgm_local = fetch_bgm(
                        recipe.background_music.source.strip(),
                        work_root,
                        user_id=user_id,
                    )
                except ValueError as ve:
                    task.status = "failed"
                    task.progress = 100
                    task.current_step = "Falhou"
                    task.error_message = f"BGM: {str(ve)[:1900]}"
                    db.commit()
                    return

            task.progress = 28
            task.current_step = "Rendering"
            db.commit()

            subtitle_paths = write_beat_srts_for_segments(
                staged,
                work_root,
                burn_subtitles=recipe.burn_subtitles,
            )

            try:
                argv = builder.build_ffmpeg_argv(
                    recipe,
                    staged,
                    out_tmp,
                    subtitle_paths=subtitle_paths,
                    bgm_path=bgm_local,
                )
            except ValueError as ve:
                task.status = "failed"
                task.progress = 100
                task.current_step = "Falhou"
                task.error_message = str(ve)[:2000]
                db.commit()
                return

            logger.info("render stitch ffmpeg start task_id=%s argv0=%s", task_id, argv[0])
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=_RENDER_TIMEOUT_SEC,
            )

            if proc.returncode != 0:
                err_tail = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()[-2000:]
                task.status = "failed"
                task.progress = 100
                task.current_step = "Falhou"
                task.error_message = f"ffmpeg falhou (exit {proc.returncode}). Trecho: {err_tail}"
                db.commit()
                return

            task.progress = 85
            task.current_step = "Uploading"
            db.commit()

            vid_id = save_generated_video_from_path(out_tmp, user_id, project_id=task.project_id)
            try:
                if os.path.isfile(out_tmp):
                    os.unlink(out_tmp)
            except OSError as oe:
                logger.warning("Não foi possível remover temp stitch %s: %s", out_tmp, oe)

            if not vid_id:
                task.status = "failed"
                task.progress = 100
                task.current_step = "Falhou"
                task.error_message = "Gravação do MP4 no storage falhou."
                db.commit()
                return

            task.result_video_path = vid_id
            task.status = "completed"
            task.progress = 100
            task.current_step = "Concluído"
            task.error_message = None
            db.commit()
        finally:
            try:
                shutil.rmtree(work_root, ignore_errors=True)
            except OSError as oe:
                logger.warning("cleanup work_dir stitch: %s", oe)
    except Exception as e:
        logger.exception("execute_render_stitch_job falhou task_id=%s", task_id)
        try:
            t = db.query(VideoRenderStitchTask).filter(VideoRenderStitchTask.id == uuid.UUID(task_id)).first()
            if t:
                t.status = "failed"
                t.error_message = str(e)[:2000]
                t.progress = 100
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()


def enqueue_render_stitch_from_api(
    db: Session,
    *,
    user_id: str,
    body: Dict[str, Any],
) -> EnqueueRenderStitchResult:
    """Validação de integridade + ``RenderStitchService.enqueue``."""
    failed_indices = body.get("failed_indices") or []
    allow_partial = bool(body.get("allow_partial_render"))
    if failed_indices and not allow_partial:
        raise ValueError(
            "Narração com beats falhados (failed_indices). Corrija ou envie allow_partial_render=true."
        )
    svc = RenderStitchService()
    return svc.enqueue(db, user_id=user_id, request_payload=body)
