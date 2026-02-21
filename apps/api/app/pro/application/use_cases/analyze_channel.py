"""Use case: análise de desempenho de um canal (Discovery)."""
from typing import Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.utils.youtube_api import validate_user_youtube_api_key
from app.services.channel_discovery import analyze_channel_performance


class AnalyzeChannelUseCase:
    def __init__(self, db: Session):
        self._db = db

    async def execute(self, user: User, channel_id: str) -> Optional[dict]:
        api_key = validate_user_youtube_api_key(self._db, user)
        return await analyze_channel_performance(channel_id, api_key)
