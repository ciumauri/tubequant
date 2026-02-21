from sqlalchemy.orm import Session

from app.schemas.starter import NicheWithScore
from app.services.starter_service import StarterService
from app.shared.exceptions import NicheNotFoundError


class GetNicheByIdUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, niche_id: int) -> NicheWithScore:
        niche = self._service.niche_repo.get_by_id(niche_id)
        if not niche:
            raise NicheNotFoundError("Niche not found")
        score = self._service.niche_score_repo.get_latest_by_niche_id(niche_id)
        return NicheWithScore(
            id=niche.id,
            name=niche.name,
            category=niche.category,
            description=niche.description,
            created_at=niche.created_at,
            score=score.score if score else None,
            competition_score=score.competition_score if score else None,
            growth_score=score.growth_score if score else None,
            monetization_score=score.monetization_score if score else None,
            outlier_rate=score.outlier_rate if score else None,
            avg_vph=score.avg_vph if score else None,
            score_calculated_at=score.calculated_at if score else None,
        )
