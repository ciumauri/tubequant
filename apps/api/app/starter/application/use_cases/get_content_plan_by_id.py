from uuid import UUID
from sqlalchemy.orm import Session

from app.shared.exceptions import PlanNotFoundError
from app.services.starter_service import StarterService


class GetContentPlanByIdUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, plan_id: str, user_id: UUID):
        plan = self._service.content_plan_repo.get_by_id(plan_id)
        if not plan or str(plan.user_id) != str(user_id):
            raise PlanNotFoundError("Content plan not found")
        return plan
