from typing import Any, Dict
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetCacheStatsUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self) -> Dict[str, Any]:
        return self._service.cache.get_cache_stats()
