"""Use case: atualiza metadados do canal pela YouTube API e snapshot."""
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.channel import ChannelResponse
from app.services.channel_service import ChannelService
from app.pro.application.use_cases.channel_response import build_channel_response


class RefreshChannelUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(
        self, channel_id: str, user_id: UUID, youtube_api_key: Optional[str] = None
    ) -> ChannelResponse:
        channel, category = self._service.refresh_channel_metadata(
            channel_id, user_id, youtube_api_key=youtube_api_key
        )
        return build_channel_response(self._service, channel, str(user_id), category)
