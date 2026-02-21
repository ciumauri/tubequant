from sqlalchemy.orm import Session
from app.services.starter_service import StarterService
from app.schemas.starter import NicheScoreResponse


class GetNicheScoreUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, niche_id: int) -> NicheScoreResponse | None:
        niche = self._service.niche_repo.get_by_id(niche_id)
        if not niche:
            return None
        score = self._service.niche_score_repo.get_latest_by_niche_id(niche_id)
        if not score:
            return None
        return NicheScoreResponse(
            niche_id=score.niche_id,
            score=score.score,
            competition_score=score.competition_score,
            growth_score=score.growth_score,
            monetization_score=score.monetization_score,
            outlier_rate=score.outlier_rate,
            avg_vph=score.avg_vph,
            calculated_at=score.calculated_at,
        )
