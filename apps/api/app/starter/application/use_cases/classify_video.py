from typing import Optional, Tuple
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class ClassifyVideoUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, video_id: str) -> Tuple[Optional[int], Optional[int]]:
        """Returns (niche_id, subniche_id)."""
        return self._service.classify_video(video_id)
