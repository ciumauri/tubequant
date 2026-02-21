"""Use case: remove canal do rastreamento do usuário."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService


class RemoveChannelUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(self, channel_id: str, user_id: UUID) -> None:
        self._service.remove_channel(channel_id, user_id)
