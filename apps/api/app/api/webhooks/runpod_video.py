"""Webhook para conclusão de render no RunPod (Serverless ou worker no Pod)."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.video.infrastructure.runpod_webhook_logic import (
    apply_runpod_completion_to_task,
    parse_runpod_style_payload,
    validate_webhook_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["webhooks"])


@router.post(
    "/runpod-video",
    summary="Webhook RunPod / GPU worker",
    description=(
        "Chamado pelo RunPod (campo webhook na API v2) ou pelo handler HTTP no Pod. "
        "Query: task_id (obrigatório), token (se VIDEO_RUNPOD_WEBHOOK_SECRET estiver definido). "
        "Opcional: header X-TubeQuant-Webhook-Token com o mesmo segredo."
    ),
)
def runpod_video_webhook(
    payload: Dict[str, Any] = Body(...),
    task_id: str = Query(..., description="UUID da VideoGenerationTask"),
    token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    x_tubequant_webhook_token: Optional[str] = Header(None, alias="X-TubeQuant-Webhook-Token"),
) -> Dict[str, str]:
    if not validate_webhook_token(
        db,
        query_token=token,
        header_token=x_tubequant_webhook_token,
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token de webhook inválido.")

    try:
        tid = uuid.UUID((task_id or "").strip())
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="task_id inválido.") from e

    st, files, err = parse_runpod_style_payload(payload)
    logger.info("Webhook RunPod recebido task_id=%s status=%s", tid, st)

    if st in ("IN_QUEUE", "IN_PROGRESS", "RUNNING", "WAITING"):
        return {"status": "ignored", "reason": st}

    if st in ("FAILED", "FAILURE"):
        msg = err or "RunPod FAILED"
        apply_runpod_completion_to_task(db, task_id=tid, output_files=None, error_message=msg)
        return {"status": "received"}

    if st in ("COMPLETED", "SUCCESS"):
        if not files:
            apply_runpod_completion_to_task(
                db,
                task_id=tid,
                output_files=None,
                error_message="COMPLETED sem output_files no payload.",
            )
        else:
            apply_runpod_completion_to_task(db, task_id=tid, output_files=files, error_message=None)
        return {"status": "received"}

    if err and not files:
        apply_runpod_completion_to_task(db, task_id=tid, output_files=None, error_message=err)
        return {"status": "received"}
    if files:
        apply_runpod_completion_to_task(db, task_id=tid, output_files=files, error_message=None)
        return {"status": "received"}

    return {"status": "ignored", "reason": "unknown_payload"}
