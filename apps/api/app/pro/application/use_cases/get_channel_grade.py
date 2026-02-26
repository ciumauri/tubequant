"""Use case: calcula grade/nota do canal."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.ranking import ChannelGradeResponse
from app.services.channel_service import ChannelService
from app.services.ranking_service import RankingService
from app.shared.exceptions import ChannelNotFoundError


class GetChannelGradeUseCase:
    def __init__(self, db: Session):
        self._channel_service = ChannelService(db)
        self._ranking_service = RankingService(db)

    def execute(self, channel_id: str, user_id: UUID) -> ChannelGradeResponse:
        channel = self._channel_service.get_channel(channel_id, user_id)
        if not channel:
            raise ChannelNotFoundError("Canal não encontrado ou não rastreado")
        growth_7d = None
        growth_30d = None
        growth_data = self._channel_service.get_growth_7d(channel_id)
        if growth_data:
            views_7d, subs_7d = growth_data
            if channel.sub_count and channel.sub_count > 0:
                growth_7d = (subs_7d / channel.sub_count) * 100
                growth_30d = growth_7d * 4.3
        grade_data = self._ranking_service.calculate_channel_grade(channel, growth_7d, growth_30d)
        return ChannelGradeResponse(**grade_data)
