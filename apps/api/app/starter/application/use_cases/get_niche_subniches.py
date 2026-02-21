from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetNicheSubnichesUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, niche_id: int):
        if not self._service.niche_repo.get_by_id(niche_id):
            return None
        return self._service.get_niche_subniches(niche_id)
