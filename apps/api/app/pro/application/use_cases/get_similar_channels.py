"""Use case: canais similares por categoria e tamanho."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService
from app.services.ranking_service import RankingService
from app.shared.exceptions import ChannelNotFoundError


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
            raise ChannelNotFoundError("Canal não encontrado ou não rastreado")
        return self._ranking_service.get_similar_channels(
            channel_id, str(user_id), limit or 10
        )
