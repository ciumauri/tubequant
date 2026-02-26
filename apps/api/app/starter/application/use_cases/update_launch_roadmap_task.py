"""Atualiza o status de uma tarefa do roadmap de 21 dias."""
from uuid import UUID

from sqlalchemy.orm import Session

from app.schemas.starter import LaunchRoadmapUpdateRequest
from app.shared.exceptions import ValidationError
from app.starter.infrastructure.repositories import UserLaunchProgressRepository
from app.starter.application.launch_roadmap_structure import VALID_TASK_IDS
from app.starter.application.channel_config_checklist_structure import (
    CHANNEL_CONFIG_VALID_TASK_IDS,
    get_parent_to_children_task_ids,
)

_ALL_VALID_TASK_IDS = VALID_TASK_IDS | CHANNEL_CONFIG_VALID_TASK_IDS
_PARENT_TO_CHILDREN = get_parent_to_children_task_ids()


class UpdateLaunchRoadmapTaskUseCase:
    def __init__(self, db: Session):
        self._repo = UserLaunchProgressRepository(db)

    def execute(self, user_id: str | UUID, payload: LaunchRoadmapUpdateRequest) -> None:
        if payload.task_id not in _ALL_VALID_TASK_IDS:
            raise ValidationError(f"Invalid task_id: {payload.task_id}")
        uid = str(user_id)
        self._repo.upsert(uid, payload.task_id, payload.status)
        # Se for item principal do checklist com subitens, marcar/desmarcar todos os subitens junto
        for child_task_id in _PARENT_TO_CHILDREN.get(payload.task_id, []):
            self._repo.upsert(uid, child_task_id, payload.status)
