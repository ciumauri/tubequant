"""Use case: estima ganhos de um canal (aceita qualquer canal no DB, rastreado ou não)."""
from typing import List, Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator
from app.shared.exceptions import ChannelNotFoundError


class EstimateChannelEarningsUseCase:
    def __init__(self, db: Session):
        self._estimator = AdvancedEarningsEstimator(db)

    def execute(
        self,
        user_id: UUID,
        channel_id: str,
        period_days: int = 30,
        country_code: Optional[str] = None,
        youtube_api_key: Optional[str] = None,
        topic_ids: Optional[List[str]] = None,
    ) -> dict:
        result = self._estimator.estimate_channel_earnings(
            channel_id,
            period_days,
            country_code,
            youtube_api_key=youtube_api_key,
            topic_ids=topic_ids,
        )
        if isinstance(result, dict) and result.get("error"):
            raise ChannelNotFoundError(result["error"])
        return result
