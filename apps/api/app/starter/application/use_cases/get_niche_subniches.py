from sqlalchemy.orm import Session

from app.services.starter_service import StarterService
from app.shared.exceptions import NicheNotFoundError


class GetNicheSubnichesUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, niche_id: int):
        if not self._service.niche_repo.get_by_id(niche_id):
            raise NicheNotFoundError(f"Niche with id {niche_id} not found")
        return self._service.get_niche_subniches(niche_id)
