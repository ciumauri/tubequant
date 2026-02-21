"""Use case: análise de desempenho de um canal (Discovery)."""
from sqlalchemy.orm import Session

from app.models.user import User
from app.utils.youtube_api import validate_user_youtube_api_key
from app.services.channel_discovery import analyze_channel_performance
from app.shared.exceptions import ChannelNotFoundError


class AnalyzeChannelUseCase:
    def __init__(self, db: Session):
        self._db = db

    async def execute(self, user: User, channel_id: str) -> dict:
        api_key = validate_user_youtube_api_key(self._db, user)
        analysis = await analyze_channel_performance(channel_id, api_key)
        if not analysis:
            raise ChannelNotFoundError("Canal não encontrado ou sem vídeos")
        return analysis
