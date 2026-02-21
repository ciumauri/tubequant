"""Use case: estima ganhos para múltiplos canais."""
from typing import List, Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService
from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator
from app.shared.exceptions import ValidationError


class BulkEstimateChannelsUseCase:
    def __init__(self, db: Session):
        self._channel_service = ChannelService(db)
        self._estimator = AdvancedEarningsEstimator(db)

    def execute(
        self,
        user_id: UUID,
        channel_ids: List[str],
        country_code: Optional[str] = None,
    ) -> dict:
        user_channels, _ = self._channel_service.list_my_channels(user_id)
        user_channel_ids = {ch.id for ch, _ in user_channels}
        invalid = [cid for cid in channel_ids if cid not in user_channel_ids]
        if invalid:
            raise ValidationError(f"Canais não encontrados ou não rastreados: {invalid}")
        results = self._estimator.bulk_estimate_channels(channel_ids, country_code)
        return {
            "results": results,
            "processed_channels": len(channel_ids),
            "filters": {"country_code": country_code},
        }
