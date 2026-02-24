"""Use case: listar nichos com scores (ranking)."""
from typing import List

from sqlalchemy.orm import Session

from app.schemas.starter import NicheWithScore, NichesResponse
from app.services.starter_service import StarterService


class GetNicheRankingUseCase:
    """Retorna nichos ordenados por score (ou growth, monetization, competition)."""

    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self,
        limit: int = 20,
        sort_by: str = "score",
        order: str = "desc",
    ) -> NichesResponse:
        niche_scores = self._service.niche_score_repo.get_all_latest()
        niches_with_score: List[NicheWithScore] = []
        for score in niche_scores:
            niche = self._service.niche_repo.get_by_id(score.niche_id)
            if niche:
                niches_with_score.append(
                    NicheWithScore(
                        id=niche.id,
                        name=niche.name,
                        category=niche.category,
                        description=niche.description,
                        created_at=niche.created_at,
                        score=score.score,
                        competition_score=score.competition_score,
                        growth_score=score.growth_score,
                        monetization_score=score.monetization_score,
                        outlier_rate=score.outlier_rate,
                        avg_vph=score.avg_vph,
                        score_calculated_at=score.calculated_at,
                    )
                )
        if sort_by == "score":
            niches_with_score.sort(key=lambda x: x.score or 0, reverse=(order == "desc"))
        elif sort_by == "growth":
            niches_with_score.sort(key=lambda x: x.growth_score or 0, reverse=(order == "desc"))
        elif sort_by == "monetization":
            niches_with_score.sort(key=lambda x: x.monetization_score or 0, reverse=(order == "desc"))
        elif sort_by == "competition":
            niches_with_score.sort(key=lambda x: x.competition_score or 100, reverse=(order != "desc"))
        elif sort_by == "name":
            niches_with_score.sort(key=lambda x: (x.name or "").lower(), reverse=(order == "desc"))
        return NichesResponse(niches=niches_with_score[:limit], total=len(niches_with_score))
