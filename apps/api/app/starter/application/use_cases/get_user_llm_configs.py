from typing import Any, Dict, List
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetUserLlmConfigsUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, user_id: str) -> List[Dict[str, Any]]:
        return self._service.get_user_llm_configs(user_id)
