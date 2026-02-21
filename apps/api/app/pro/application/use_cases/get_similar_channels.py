"""Use case: canais similares por categoria e tamanho."""
from uuid import UUID
from typing import Optional
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService
from app.services.ranking_service import RankingService


class GetSimilarChannelsUseCase:
    def __init__(self, db: Session):
        self._channel_service = ChannelService(db)
        self._ranking_service = RankingService(db)

    def execute(
        self,
        channel_id: str,
        user_id: UUID,
        limit: int = 10,
    ):
        channel = self._channel_service.get_channel(channel_id, user_id)
        if not channel:
            return None
        return self._ranking_service.get_similar_channels(
            channel_id, str(user_id), limit or 10
        )
