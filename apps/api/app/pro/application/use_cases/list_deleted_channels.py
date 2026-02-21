"""Use case: lista canais excluídos que o usuário rastreava."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.channel import ChannelResponse
from app.services.channel_service import ChannelService
from app.pro.application.use_cases.channel_response import build_channel_response


class ListDeletedChannelsUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(self, user_id: UUID) -> list[ChannelResponse]:
        channels = self._service.list_deleted_channels(user_id)
        user_id_str = str(user_id)
        return [build_channel_response(self._service, ch, user_id_str, cat) for ch, cat in channels]
