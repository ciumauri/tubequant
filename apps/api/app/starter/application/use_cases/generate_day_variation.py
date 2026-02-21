from uuid import UUID
from typing import Dict, Any
from sqlalchemy.orm import Session

from app.services.starter_service import StarterService
from app.shared.exceptions import PlanNotFoundError


class GenerateDayVariationUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, user_id: UUID, plan_id: str, day_number: int) -> Dict[str, Any]:
        result = self._service.generate_day_variation(user_id, plan_id, day_number)
        if not result:
            raise PlanNotFoundError("Plan or day not found")
        return result
