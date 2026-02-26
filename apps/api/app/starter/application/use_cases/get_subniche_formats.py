from typing import List
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService
from app.shared.exceptions import NicheNotFoundError


class GetSubnicheFormatsUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, subniche_id: int) -> List:
        subniche = self._service.subniche_repo.get_by_id(subniche_id)
        if not subniche:
            raise NicheNotFoundError("Subniche not found")
        return self._service.get_subniche_formats(subniche_id)
