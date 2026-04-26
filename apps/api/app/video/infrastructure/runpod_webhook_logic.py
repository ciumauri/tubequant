"""Parse de webhooks RunPod / worker no Pod e atualização de VideoGenerationTask."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.video_generation_task import VideoGenerationTask
from app.services.video_runpod_integration_service import resolve_runpod_integration
from app.video.infrastructure.runpod_client import RunPodClient

logger = logging.getLogger(__name__)


def validate_webhook_token(
    db: Session,
    *,
    query_token: Optional[str],
    header_token: Optional[str],
) -> bool:
    secret = (resolve_runpod_integration(db).video_runpod_webhook_secret or "").strip()
    if not secret:
        logger.warning("VIDEO_RUNPOD_WEBHOOK_SECRET vazio: webhook aceito sem validação (não use em produção).")
        return True
    got = (header_token or query_token or "").strip()
    return bool(got) and got == secret


def parse_runpod_style_payload(body: Dict[str, Any]) -> Tuple[str, Optional[List[str]], Optional[str]]:
    """
    Retorna (status_upper, output_files, error_message).
    status: COMPLETED | FAILED | IN_QUEUE | ... (outros ignorados no handler)
    """
    status = str(body.get("status") or "").upper()
    err_raw = body.get("error") or body.get("errorMessage") or body.get("message")
    err: Optional[str] = str(err_raw) if err_raw is not None else None

    out = body.get("output")
    files: Optional[List[str]] = None
    if isinstance(out, dict):
        raw = out.get("output_files") or out.get("video_urls") or out.get("urls")
        if isinstance(raw, str):
            files = [raw]
        elif isinstance(raw, list):
            files = [str(x) for x in raw if x is not None]
        one = out.get("video_url") or out.get("url")
        if one and not files:
            files = [str(one)]
    elif isinstance(out, list):
        files = [str(x) for x in out if x is not None]

    return status, files, err


def apply_runpod_completion_to_task(
    db: Session,
    *,
    task_id: uuid.UUID,
    output_files: Optional[List[str]],
    error_message: Optional[str],
) -> Optional[VideoGenerationTask]:
    task = db.query(VideoGenerationTask).filter(VideoGenerationTask.id == task_id).first()
    if not task:
        logger.warning("Webhook RunPod: task %s não encontrada", task_id)
        return None
    if task.status in ("completed", "failed"):
        logger.info("Webhook RunPod: task %s já terminal (%s), idempotente", task_id, task.status)
        return task

    pod_id = (task.runpod_pod_id or "").strip()

    if error_message:
        task.status = "failed"
        task.progress = 0
        task.current_step = "Falhou"
        task.error_message = error_message[:8000] if error_message else "RunPod FAILED"
        task.output_files = None
    elif output_files:
        task.status = "completed"
        task.progress = 100
        task.current_step = "Finalizado"
        task.output_files = output_files
        task.error_message = None
    else:
        task.status = "failed"
        task.current_step = "Falhou"
        task.error_message = "Webhook RunPod sem output_files e sem error."
    db.commit()

    rp = resolve_runpod_integration(db)
    if pod_id and (rp.runpod_api_key or "").strip():
        try:
            client = RunPodClient(
                api_key=rp.runpod_api_key,
                rest_base_url=rp.runpod_rest_base_url,
                serverless_base_url=rp.runpod_serverless_api_base_url,
            )
            client.delete_pod(pod_id)
            logger.info("RunPod pod %s terminado após render (task %s)", pod_id, task_id)
        except Exception as e:
            logger.warning("Falha ao apagar pod RunPod %s: %s", pod_id, e)

    return task
