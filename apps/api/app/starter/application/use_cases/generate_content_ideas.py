from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GenerateContentIdeasUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self,
        user_id: str,
        niche: str,
        subniche: str,
        count: int = 10,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._service.generate_content_ideas(
            user_id=user_id,
            niche=niche,
            subniche=subniche,
            count=count,
            provider=provider,
            model=model,
        )
