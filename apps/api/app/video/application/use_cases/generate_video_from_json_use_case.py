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
) -> EnqueueVideoGenerationResult:
    """
    Cria task no DB e enfileira no worker.
    `config` é o JSON bruto (lista de grupos).
    """

    # Validação forte: garante limites (300s total, 10 cenas/grupo) antes de entrar na fila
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
    # (por ex. durante dev/hot-reload). O worker é quem precisa do Celery.
    try:
        from app.video.worker.video_tasks import generate_video_from_json_task
    except ModuleNotFoundError as e:
        raise RuntimeError(
            "Celery não está instalado no ambiente da API. "
            "Instale dependências do worker (celery) ou rode o backend com a imagem/venv atualizada."
        ) from e

    generate_video_from_json_task.delay(
        task_id=str(task.id),
        user_id=str(task.user_id),
        config=config,
        project_id=project_id,
    )

    return EnqueueVideoGenerationResult(
        task_id=str(task.id),
        status_url=f"/api/video/generation-status/{task.id}",
    )

