from typing import Optional, Tuple
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetRecommendationsUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self,
        goal: str,
        country: Optional[str] = None,
        time_available_hours: Optional[int] = None,
    ) -> Tuple[list, list]:
        return self._service.get_recommendations(
            goal=goal, country=country, time_available_hours=time_available_hours
        )
