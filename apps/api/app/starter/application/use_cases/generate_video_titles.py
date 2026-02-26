from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GenerateVideoTitlesUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self,
        user_id: str,
        topic: str,
        niche: str,
        count: int = 5,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._service.generate_video_titles(
            user_id=user_id,
            topic=topic,
            niche=niche,
            count=count,
            provider=provider,
            model=model,
        )
