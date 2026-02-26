from uuid import UUID
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService
from app.starter.infrastructure.repositories import UserLaunchProgressRepository
from app.starter.application.launch_roadmap_structure import PHASE_2_COMPLETE_TASK_IDS


class GetContentPlanStatusUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)
        self._launch_repo = UserLaunchProgressRepository(db)

    def execute(self, user_id: UUID):
        data = self._service.get_content_plan_status(user_id)
        status_map = self._launch_repo.get_status_map(str(user_id))
        data["can_generate_content_plan"] = all(
            status_map.get(tid) == "completed" for tid in PHASE_2_COMPLETE_TASK_IDS
        )
        return data
