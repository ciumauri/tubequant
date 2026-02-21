"""Use case: adiciona canal para rastreamento."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.channel import ChannelCreate, ChannelResponse
from app.services.channel_service import ChannelService
from app.pro.application.use_cases.channel_response import build_channel_response


class AddChannelUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(self, user_id: UUID, data: ChannelCreate) -> ChannelResponse:
        channel, category = self._service.add_channel(user_id, data)
        return build_channel_response(self._service, channel, str(user_id), category)
