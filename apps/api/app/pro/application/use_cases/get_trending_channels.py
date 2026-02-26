"""Use case: canais em alta/trending (Discovery)."""
from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.utils.youtube_api import validate_user_youtube_api_key
from app.services.channel_discovery import get_trending_channels


class GetTrendingChannelsUseCase:
    def __init__(self, db: Session):
        self._db = db

    async def execute(
        self,
        user: User,
        category_id: Optional[str] = None,
        country: str = "BR",
        max_results: int = 50,
    ) -> List[dict]:
        api_key = validate_user_youtube_api_key(self._db, user)
        return await get_trending_channels(
            category_id=category_id,
            country=country,
            max_results=max_results,
            api_key=api_key,
        )
