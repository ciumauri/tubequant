from typing import Dict
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetClassifierStatsUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self) -> Dict[str, int]:
        return self._service.get_classifier_stats()
