"""Use case: explora nichos (categorias) dos canais do usuário + sugeridas."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.niche import NicheExploreItem, NicheExploreResponse
from app.services.niche_service import NicheService


class ExploreNichesUseCase:
    def __init__(self, db: Session):
        self._service = NicheService(db)

    def execute(self, user_id: UUID) -> NicheExploreResponse:
        data = self._service.explore(user_id)
        return NicheExploreResponse(
            niches=[NicheExploreItem(**n) for n in data["niches"]],
            total_hot=data["total_hot"],
            total_monitored=data["total_monitored"],
            max_growth=data["max_growth"],
        )
