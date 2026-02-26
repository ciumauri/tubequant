from uuid import UUID
from typing import Tuple, List, Any
from sqlalchemy.orm import Session

from app.services.starter_service import StarterService
from app.shared.exceptions import PlanNotFoundError


class GetPlanProgressUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, user_id: UUID, plan_id: str) -> Tuple[List[Any], float]:
        plan = self._service.content_plan_repo.get_by_id(plan_id)
        if not plan or str(plan.user_id) != str(user_id):
            raise PlanNotFoundError("Content plan not found")
        progress_list, completion_rate = self._service.get_plan_progress(user_id, plan_id)
        return progress_list, completion_rate
