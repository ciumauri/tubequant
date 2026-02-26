"""Use case: histórico de crescimento do canal."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService
from app.shared.exceptions import ChannelNotFoundError


class GetChannelGrowthHistoryUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(self, channel_id: str, user_id: UUID, days: int = 30) -> list[dict]:
        user_channels, _ = self._service.list_my_channels(user_id)
        if not any(ch.id == channel_id for ch, _ in user_channels):
            raise ChannelNotFoundError("Canal não encontrado")
        return self._service.get_growth_history(channel_id, days)
