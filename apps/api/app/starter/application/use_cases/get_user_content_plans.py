from uuid import UUID
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetUserContentPlansUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, user_id: UUID):
        return self._service.get_user_plans(user_id)
