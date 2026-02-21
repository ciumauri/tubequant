"""Use case: estima ganhos de um canal."""
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService
from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator
from app.shared.exceptions import ChannelNotFoundError


class EstimateChannelEarningsUseCase:
    def __init__(self, db: Session):
        self._channel_service = ChannelService(db)
        self._estimator = AdvancedEarningsEstimator(db)

    def execute(
        self,
        user_id: UUID,
        channel_id: str,
        period_days: int = 30,
        country_code: Optional[str] = None,
    ) -> dict:
        user_channels, _ = self._channel_service.list_my_channels(user_id)
        if not any(ch.id == channel_id for ch, _ in user_channels):
            raise ChannelNotFoundError("Canal não encontrado ou não rastreado")
        result = self._estimator.estimate_channel_earnings(channel_id, period_days, country_code)
        if isinstance(result, dict) and result.get("error"):
            raise ChannelNotFoundError(result["error"])
        return result
