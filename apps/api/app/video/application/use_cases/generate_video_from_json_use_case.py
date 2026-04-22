"""Use case: disparar geração de vídeo a partir de JSON.

Responsabilidade:
- Validar o payload (DTOs do domínio)
- Criar VideoGenerationTask (pending)
- Enfileirar render local (Celery), RunPod Serverless (HTTP) ou orquestração Pod (Celery leve)
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.video_generation_task import VideoGenerationTask
from app.services.platform_settings_service import (
    get_effective_video_embed_subtitles,
    get_effective_video_render_strategy,
)
from app.video.domain.video_spec import parse_video_config
from app.video.infrastructure.video_render_strategy import VideoRenderStrategy

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EnqueueVideoGenerationResult:
    task_id: str
    status_url: str


def enqueue_video_generation_from_json(
    db: Session,
    *,
    user_id: str,
    config: List[Dict[str, Any]],
    project_id: Optional[str] = None,
    narration_path: Optional[str] = None,
    subtitles_paragraphs: Optional[List[str]] = None,
) -> EnqueueVideoGenerationResult:
    """
    Cria task no DB e enfileira no worker.
    `config` é o JSON bruto (lista de grupos).
    narration_path: path relativo da narração em storage/audio (ex.: narration_async_xxx.mp3). Worker lê no backend.
    """

    # Validação forte: limites em video_spec (ex.: 1200s total, 260 cenas/grupo)
    parse_video_config(config)

    strategy = get_effective_video_render_strategy(db)
    embed_subtitles = get_effective_video_embed_subtitles(db)
    eff_subtitles_paragraphs = (subtitles_paragraphs or None) if embed_subtitles else None

    if strategy in (VideoRenderStrategy.LOCAL_STOCK, VideoRenderStrategy.LOCAL_STOCK_HYBRID):
        from app.services.stock_video_platform_settings_service import stock_broll_any_configured

        if not stock_broll_any_configured(db):
            raise ValueError(
                "Para a estratégia local_stock é necessário pelo menos uma fonte utilizável com credenciais. "
                "No admin (Stock / Vídeo), active «Usar Pixabay» ou «Usar Vecteezy» se usar só vídeo IA, "
                "ou deixe as chaves preenchidas (Pixabay e/ou Vecteezy são usadas automaticamente nesse modo "
                "quando nenhum toggle está ligado). Alternativa: variáveis PEXELS_API_KEY, PIXABAY_API_KEY ou "
                "VECTEEZY_ACCOUNT_ID + VECTEEZY_API_KEY no ambiente da API."
            )

    task = VideoGenerationTask(
        id=uuid.uuid4(),
        user_id=uuid.UUID(user_id),
        status="pending",
        progress=0,
        current_step="Enfileirado",
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    logger.info(
        "VIDEO_RENDER_STRATEGY=%s embed_subtitles=%s task_id=%s",
        strategy.value,
        embed_subtitles,
        task.id,
    )

    if strategy == VideoRenderStrategy.RUNPOD_SERVERLESS:
        from app.video.infrastructure.runpod_dispatch import dispatch_runpod_serverless

        dispatch_runpod_serverless(
            db,
            task,
            user_id=str(task.user_id),
            config=config,
            project_id=project_id,
            narration_path=(narration_path or "").strip() or None,
            subtitles_paragraphs=eff_subtitles_paragraphs,
            embed_subtitles=embed_subtitles,
        )
        return EnqueueVideoGenerationResult(
            task_id=str(task.id),
            status_url=f"/api/video/generation-status/{task.id}",
        )

    # LOCAL e RUNPOD_POD precisam do worker Celery (Redis)
    try:
        from app.video.worker import video_tasks as video_worker_tasks
    except ModuleNotFoundError as e:
        missing = getattr(e, "name", None) or "dependência"
        raise RuntimeError(
            f"Dependência do worker de vídeo não está instalada no ambiente da API ({missing}). "
            "Rebuild a imagem/venv da API para instalar os requirements (celery, moviepy) "
            "e suba o serviço `video_worker` (Celery) no Docker Compose."
        ) from e

    use_stock_broll = strategy in (
        VideoRenderStrategy.LOCAL_STOCK,
        VideoRenderStrategy.LOCAL_STOCK_HYBRID,
    )
    stock_broll_hybrid = strategy == VideoRenderStrategy.LOCAL_STOCK_HYBRID

    if strategy == VideoRenderStrategy.RUNPOD_POD:
        video_worker_tasks.runpod_pod_orchestrate_video_task.delay(
            task_id=str(task.id),
            user_id=str(task.user_id),
            config=config,
            project_id=project_id,
            narration_path=(narration_path or "").strip() or None,
            subtitles_paragraphs=eff_subtitles_paragraphs,
            embed_subtitles=embed_subtitles,
        )
    else:
        video_worker_tasks.generate_video_from_json_task.delay(
            task_id=str(task.id),
            user_id=str(task.user_id),
            config=config,
            project_id=project_id,
            narration_path=(narration_path or "").strip() or None,
            subtitles_paragraphs=eff_subtitles_paragraphs,
            use_stock_broll=use_stock_broll,
            stock_broll_hybrid=stock_broll_hybrid,
            embed_subtitles=embed_subtitles,
        )

    return EnqueueVideoGenerationResult(
        task_id=str(task.id),
        status_url=f"/api/video/generation-status/{task.id}",
    )

