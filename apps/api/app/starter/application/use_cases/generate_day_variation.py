from uuid import UUID
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GenerateDayVariationUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, user_id: UUID, plan_id: str, day_number: int) -> Optional[Dict[str, Any]]:
        return self._service.generate_day_variation(user_id, plan_id, day_number)
