from uuid import UUID
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService
from app.shared.exceptions import PlanNotFoundError


class DeleteContentPlanUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, plan_id: str, user_id: UUID) -> None:
        plan = self._service.content_plan_repo.get_by_id(plan_id)
        if not plan or str(plan.user_id) != str(user_id):
            raise PlanNotFoundError("Content plan not found")
        self._service.content_plan_repo.delete(plan)
