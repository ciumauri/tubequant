from typing import Any, Dict
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetLlmUsageStatsUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        return self._service.get_llm_usage_stats(user_id, days)
