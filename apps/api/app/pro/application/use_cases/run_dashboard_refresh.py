"""Use case: executa refresh manual do dashboard (scraper + analyzer)."""
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.jobs_service import JobsService


class RunDashboardRefreshUseCase:
    def __init__(self, db: Session):
        self._service = JobsService(db)

    def execute(self, user_id: UUID, youtube_api_key: Optional[str] = None) -> dict:
        return self._service.run_refresh_for_user(user_id, youtube_api_key=youtube_api_key)
