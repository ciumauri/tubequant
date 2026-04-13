"""Celery dedicado ao Meta AI (Playwright): fila isolada, concorrência 1 no Docker.

Logs: logger ``meta_ai.celery`` (prefixo estável para grep/métricas).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict
from typing import Any

from celery import Celery

from app.core.config import settings
from app.core.database import SessionLocal
from app.integrations.meta_ai_playwright.factory import get_meta_ai_generation_port
from app.integrations.meta_ai_playwright.kit_task_sync import sync_meta_ai_kit_task
from app.integrations.meta_ai_playwright.types import ResultadoMetaAi

logger = logging.getLogger("meta_ai.celery")

META_AI_QUEUE = (settings.meta_ai_celery_queue or "meta_ai").strip() or "meta_ai"

_SOFT_IMG = max(120, int(settings.meta_ai_image_soft_time_limit_seconds))
_HARD_IMG = max(_SOFT_IMG + 60, int(settings.meta_ai_image_time_limit_seconds))

_SOFT_VID = max(300, int(settings.meta_ai_video_soft_time_limit_seconds))
_HARD_VID = max(_SOFT_VID + 60, int(settings.meta_ai_video_time_limit_seconds))

celery_app = Celery(
    "tubequant_meta_ai",
    broker=(settings.redis_url or "redis://localhost:6379/0"),
)

celery_app.conf.update(
    task_track_started=True,
    task_default_queue=META_AI_QUEUE,
)


def _resultado_to_dict(r: ResultadoMetaAi) -> dict[str, Any]:
    return asdict(r)


def _run_async(coro: Any) -> Any:
    return asyncio.run(coro)


def _metadetail(r: ResultadoMetaAi) -> str | None:
    m = r.metadados
    if not isinstance(m, dict):
        return None
    parts: list[str] = []
    if m.get("page_url"):
        parts.append(f"url={m['page_url']}")
    if m.get("hint"):
        parts.append(str(m["hint"]))
    if m.get("detail"):
        parts.append(str(m["detail"]))
    if parts:
        return " ".join(parts)[:500]
    return None


@celery_app.task(
    bind=True,
    name="tubequant.meta_ai.generate_image",
    queue=META_AI_QUEUE,
    time_limit=_HARD_IMG,
    soft_time_limit=_SOFT_IMG,
)
def meta_ai_generate_image_task(
    self,
    *,
    prompt: str,
    user_id: str,
    aspect_ratio: str | None = None,
    project_id: str | None = None,
    timeout_s: float = 480.0,
    reference_paths: list[str] | None = None,
    kit_image_task_id: str | None = None,
) -> dict[str, Any]:
    sync_meta_ai_kit_task(kit_image_task_id, user_id, mark_processing=True)
    logger.info(
        "meta_ai task=start op=generate_image user_id=%s prompt_len=%s queue=%s",
        user_id,
        len(prompt or ""),
        META_AI_QUEUE,
    )
    db = SessionLocal()
    try:
        port = get_meta_ai_generation_port(db=db)
        r = _run_async(
            port.gerar_imagem(
                prompt,
                aspect_ratio=aspect_ratio,
                user_id=user_id,
                project_id=project_id,
                timeout_s=timeout_s,
                reference_paths=reference_paths,
            )
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("meta_ai task=error op=generate_image: %s", exc)
        sync_meta_ai_kit_task(
            kit_image_task_id,
            user_id,
            ok=False,
            erro_codigo="meta_ai_playwright_error",
            err_detail=str(exc)[:500],
            is_video=False,
        )
        return _resultado_to_dict(
            ResultadoMetaAi(
                ok=False,
                erro_codigo="meta_ai_playwright_error",
                metadados={"detail": str(exc)[:500]},
            )
        )
    finally:
        db.close()

    sync_meta_ai_kit_task(
        kit_image_task_id,
        user_id,
        ok=bool(r.ok),
        storage_id=r.storage_id,
        erro_codigo=r.erro_codigo,
        err_detail=_metadetail(r),
        is_video=False,
    )
    logger.info(
        "meta_ai task=done op=generate_image ok=%s erro_codigo=%s",
        r.ok,
        r.erro_codigo,
    )
    return _resultado_to_dict(r)


@celery_app.task(
    bind=True,
    name="tubequant.meta_ai.generate_video",
    queue=META_AI_QUEUE,
    time_limit=_HARD_VID,
    soft_time_limit=_SOFT_VID,
)
def meta_ai_generate_video_task(
    self,
    *,
    prompt: str,
    user_id: str,
    aspect_ratio: str | None = None,
    project_id: str | None = None,
    timeout_s: float = 600.0,
    reference_paths: list[str] | None = None,
    kit_image_task_id: str | None = None,
) -> dict[str, Any]:
    sync_meta_ai_kit_task(kit_image_task_id, user_id, mark_processing=True)
    logger.info(
        "meta_ai task=start op=generate_video user_id=%s prompt_len=%s queue=%s",
        user_id,
        len(prompt or ""),
        META_AI_QUEUE,
    )
    db = SessionLocal()
    try:
        port = get_meta_ai_generation_port(db=db)
        r = _run_async(
            port.gerar_video(
                prompt,
                aspect_ratio=aspect_ratio,
                user_id=user_id,
                project_id=project_id,
                timeout_s=timeout_s,
                reference_paths=reference_paths,
            )
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("meta_ai task=error op=generate_video: %s", exc)
        sync_meta_ai_kit_task(
            kit_image_task_id,
            user_id,
            ok=False,
            erro_codigo="meta_ai_playwright_error",
            err_detail=str(exc)[:500],
            is_video=True,
        )
        return _resultado_to_dict(
            ResultadoMetaAi(
                ok=False,
                erro_codigo="meta_ai_playwright_error",
                metadados={"detail": str(exc)[:500]},
            )
        )
    finally:
        db.close()

    sync_meta_ai_kit_task(
        kit_image_task_id,
        user_id,
        ok=bool(r.ok),
        storage_id=r.storage_id,
        erro_codigo=r.erro_codigo,
        err_detail=_metadetail(r),
        is_video=True,
    )
    logger.info(
        "meta_ai task=done op=generate_video ok=%s erro_codigo=%s",
        r.ok,
        r.erro_codigo,
    )
    return _resultado_to_dict(r)
