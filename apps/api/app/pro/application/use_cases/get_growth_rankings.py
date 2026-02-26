"""Use case: rankings de canais com maior crescimento."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService


class GetGrowthRankingsUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(self, user_id: UUID, limit: int = 10) -> list[dict]:
        return self._service.get_growth_rankings(user_id, limit)
