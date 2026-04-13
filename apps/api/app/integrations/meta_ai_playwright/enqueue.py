"""Enfileirar geração Meta AI na fila Celery ``meta_ai`` (worker separado do vídeo JSON)."""

from __future__ import annotations

from typing import Any


def enqueue_meta_ai_generate_image(
    *,
    prompt: str,
    user_id: str,
    aspect_ratio: str | None = None,
    project_id: str | None = None,
    timeout_s: float = 300.0,
    reference_paths: list[str] | None = None,
) -> Any:
    """Devolve ``AsyncResult`` Celery (``.id``, ``.get()``). Requer Redis e ``meta_ai_worker`` activo."""
    from app.integrations.meta_ai_playwright.celery_worker import meta_ai_generate_image_task

    return meta_ai_generate_image_task.delay(
        prompt=prompt,
        user_id=user_id,
        aspect_ratio=aspect_ratio,
        project_id=project_id,
        timeout_s=timeout_s,
        reference_paths=reference_paths,
    )


def enqueue_meta_ai_generate_video(
    *,
    prompt: str,
    user_id: str,
    aspect_ratio: str | None = None,
    project_id: str | None = None,
    timeout_s: float = 600.0,
    reference_paths: list[str] | None = None,
) -> Any:
    from app.integrations.meta_ai_playwright.celery_worker import meta_ai_generate_video_task

    return meta_ai_generate_video_task.delay(
        prompt=prompt,
        user_id=user_id,
        aspect_ratio=aspect_ratio,
        project_id=project_id,
        timeout_s=timeout_s,
        reference_paths=reference_paths,
    )
