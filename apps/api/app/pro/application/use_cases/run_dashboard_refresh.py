"""Use case: executa refresh manual do dashboard (scraper + analyzer)."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.jobs_service import JobsService


class RunDashboardRefreshUseCase:
    def __init__(self, db: Session):
        self._service = JobsService(db)

    def execute(self, user_id: UUID) -> dict:
        return self._service.run_refresh_for_user(user_id)
