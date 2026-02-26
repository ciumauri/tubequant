from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GenerateVideoScriptUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self,
        user_id: str,
        niche: str,
        subniche: str,
        duration_minutes: int = 10,
        style: str = "educational",
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._service.generate_video_script(
            user_id=user_id,
            niche=niche,
            subniche=subniche,
            duration_minutes=duration_minutes,
            style=style,
            provider=provider,
            model=model,
        )
