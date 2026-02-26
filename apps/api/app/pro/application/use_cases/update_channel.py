"""Use case: atualiza metadados do canal (ex: categoria)."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.channel import ChannelResponse, ChannelUpdate
from app.services.channel_service import ChannelService
from app.pro.application.use_cases.channel_response import build_channel_response


class UpdateChannelUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(self, channel_id: str, user_id: UUID, data: ChannelUpdate) -> ChannelResponse:
        channel, category = self._service.update_channel(channel_id, user_id, data)
        return build_channel_response(self._service, channel, str(user_id), category)
