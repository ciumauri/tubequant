"""Use case: disparar geração de vídeo a partir de JSON.

Responsabilidade:
- Validar o payload (DTOs do domínio)
- Criar VideoGenerationTask (pending)
- Enfileirar job para o worker (Celery/Redis)
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.video_generation_task import VideoGenerationTask
from app.video.domain.video_spec import parse_video_config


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

    # Validação forte: garante limites (300s total, 50 cenas/grupo) antes de entrar na fila
    parse_video_config(config)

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

    # Lazy import: a API não deve falhar ao subir caso o Celery não esteja instalado
    try:
        from app.video.worker.video_tasks import generate_video_from_json_task
    except ModuleNotFoundError as e:
        missing = getattr(e, "name", None) or "dependência"
        raise RuntimeError(
            f"Dependência do worker de vídeo não está instalada no ambiente da API ({missing}). "
            "Rebuild a imagem/venv da API para instalar os requirements (celery, moviepy) "
            "e suba o serviço `video_worker` (Celery) no Docker Compose."
        ) from e

    generate_video_from_json_task.delay(
        task_id=str(task.id),
        user_id=str(task.user_id),
        config=config,
        project_id=project_id,
        narration_path=(narration_path or "").strip() or None,
        subtitles_paragraphs=subtitles_paragraphs or None,
    )

    return EnqueueVideoGenerationResult(
        task_id=str(task.id),
        status_url=f"/api/video/generation-status/{task.id}",
    )

