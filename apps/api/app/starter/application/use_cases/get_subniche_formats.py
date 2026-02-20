from typing import List
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetSubnicheFormatsUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, subniche_id: int) -> List:
        subniche = self._service.subniche_repo.get_by_id(subniche_id)
        if not subniche:
            raise ValueError("Subniche not found")
        return self._service.get_subniche_formats(subniche_id)
