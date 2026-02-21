"""Use case: busca canais por palavra-chave (Discovery)."""
from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.utils.youtube_api import validate_user_youtube_api_key
from app.services.channel_discovery import search_channels_by_keyword


class SearchChannelsUseCase:
    def __init__(self, db: Session):
        self._db = db

    async def execute(
        self,
        user: User,
        q: str,
        max_results: int = 50,
        min_subscribers: int = 10000,
        max_subscribers: Optional[int] = None,
        country: str = "BR",
    ) -> List[dict]:
        api_key = validate_user_youtube_api_key(self._db, user)
        return await search_channels_by_keyword(
            keyword=q,
            max_results=max_results,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            country=country,
            api_key=api_key,
        )
