"""Atualiza o status de uma tarefa do roadmap de 21 dias."""
from uuid import UUID

from sqlalchemy.orm import Session

from app.schemas.starter import LaunchRoadmapUpdateRequest
from app.shared.exceptions import ValidationError
from app.starter.infrastructure.repositories import UserLaunchProgressRepository
from app.starter.application.launch_roadmap_structure import VALID_TASK_IDS


class UpdateLaunchRoadmapTaskUseCase:
    def __init__(self, db: Session):
        self._repo = UserLaunchProgressRepository(db)

    def execute(self, user_id: str | UUID, payload: LaunchRoadmapUpdateRequest) -> None:
        if payload.task_id not in VALID_TASK_IDS:
            raise ValidationError(f"Invalid task_id: {payload.task_id}")
        uid = str(user_id)
        self._repo.upsert(uid, payload.task_id, payload.status)
