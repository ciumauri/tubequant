"""Montagem de payload e disparo RunPod Serverless."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.video_generation_task import VideoGenerationTask
from app.services.video_runpod_integration_service import (
    ResolvedRunPodIntegration,
    resolve_runpod_integration,
)
from app.video.infrastructure.runpod_client import RunPodClient, RunPodClientError

logger = logging.getLogger(__name__)


def build_runpod_webhook_url(
    db: Session,
    *,
    task_id: str,
    rp: Optional[ResolvedRunPodIntegration] = None,
) -> str:
    r = rp or resolve_runpod_integration(db)
    base = (r.api_public_base_url or "").strip().rstrip("/")
    if not base:
        raise RunPodClientError(
            "Defina a URL pública da API para webhooks RunPod: Admin → Vídeo → integração RunPod, "
            "ou variável API_PUBLIC_BASE_URL no .env."
        )
    secret = (r.video_runpod_webhook_secret or "").strip()
    q = f"task_id={quote(task_id, safe='')}"
    if secret:
        q += f"&token={quote(secret, safe='')}"
    return f"{base}/api/webhooks/runpod-video?{q}"


def build_runpod_render_input(
    *,
    task_id: str,
    user_id: str,
    config: List[Dict[str, Any]],
    project_id: Optional[str] = None,
    narration_path: Optional[str] = None,
    subtitles_paragraphs: Optional[List[str]] = None,
    tubequant_webhook_url: Optional[str] = None,
    embed_subtitles: bool = True,
) -> Dict[str, Any]:
    r2: Dict[str, str] = {}
    if (settings.r2_account_id or "").strip():
        r2 = {
            "account_id": (settings.r2_account_id or "").strip(),
            "access_key_id": (settings.r2_access_key_id or "").strip(),
            "secret_access_key": (settings.r2_secret_access_key or "").strip(),
            "bucket_name": (settings.r2_bucket_name or "").strip(),
        }
    if not embed_subtitles:
        subtitles_paragraphs = None
    payload: Dict[str, Any] = {
        "tubequant_task_id": task_id,
        "tubequant_user_id": user_id,
        "config": config,
        "project_id": project_id,
        "narration_path": narration_path,
        "subtitles_paragraphs": subtitles_paragraphs,
        "embed_subtitles": embed_subtitles,
        "r2": r2,
    }
    if tubequant_webhook_url:
        payload["tubequant_webhook_url"] = tubequant_webhook_url
    return payload


def dispatch_runpod_serverless(
    db: Session,
    task: VideoGenerationTask,
    *,
    user_id: str,
    config: List[Dict[str, Any]],
    project_id: Optional[str] = None,
    narration_path: Optional[str] = None,
    subtitles_paragraphs: Optional[List[str]] = None,
    embed_subtitles: bool = True,
) -> None:
    try:
        rp = resolve_runpod_integration(db)
        webhook = build_runpod_webhook_url(db, task_id=str(task.id), rp=rp)
        input_payload = build_runpod_render_input(
            task_id=str(task.id),
            user_id=user_id,
            config=config,
            project_id=project_id,
            narration_path=narration_path,
            subtitles_paragraphs=subtitles_paragraphs,
            tubequant_webhook_url=webhook,
            embed_subtitles=embed_subtitles,
        )
        client = RunPodClient(
            api_key=rp.runpod_api_key,
            rest_base_url=rp.runpod_rest_base_url,
            serverless_base_url=rp.runpod_serverless_api_base_url,
        )
        job = client.serverless_run(
            rp.runpod_serverless_endpoint_id,
            input_payload,
            webhook=webhook,
        )
    except RunPodClientError as e:
        task.status = "failed"
        task.current_step = "Falhou"
        task.error_message = str(e)
        db.commit()
        raise
    jid = job.get("id")
    task.status = "processing"
    task.progress = 10
    task.current_step = "RunPod Serverless (GPU)"
    if jid:
        task.external_job_id = str(jid)[:128]
    db.commit()
    logger.info(
        "VIDEO_RENDER_STRATEGY=runpod_serverless task_id=%s runpod_job_id=%s",
        task.id,
        task.external_job_id,
    )
