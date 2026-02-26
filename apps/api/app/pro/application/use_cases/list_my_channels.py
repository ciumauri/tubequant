"""Use case: lista canais rastreados do usuário (com paginação)."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.channel import ChannelResponse, ChannelsListResponse
from app.services.channel_service import ChannelService
from app.pro.application.use_cases.channel_response import build_channel_response


class ListMyChannelsUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(
        self, user_id: UUID, limit: int | None = None, offset: int = 0
    ) -> ChannelsListResponse:
        items, total = self._service.list_my_channels(user_id, limit=limit, offset=offset)
        user_id_str = str(user_id)
        limit_val = limit if limit is not None else total
        return ChannelsListResponse(
            items=[build_channel_response(self._service, ch, user_id_str, cat) for ch, cat in items],
            total=total,
            limit=limit_val,
            offset=offset,
        )
