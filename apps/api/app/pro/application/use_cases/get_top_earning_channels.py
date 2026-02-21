"""Use case: canais com maiores estimativas de ganhos."""
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService
from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator


class GetTopEarningChannelsUseCase:
    def __init__(self, db: Session):
        self._channel_service = ChannelService(db)
        self._estimator = AdvancedEarningsEstimator(db)

    def execute(
        self,
        user_id: UUID,
        limit: int = 20,
        country_code: Optional[str] = None,
    ) -> dict:
        user_channels, _ = self._channel_service.list_my_channels(user_id)
        user_channel_ids = [ch.id for ch, _ in user_channels]
        if not user_channel_ids:
            return {"channels": [], "message": "Nenhum canal rastreado"}
        results = self._estimator.bulk_estimate_channels(user_channel_ids, country_code)
        channel_earnings = []
        for channel_id, earnings in results.items():
            if "error" not in earnings:
                channel = next((ch for ch, _ in user_channels if ch.id == channel_id), None)
                if channel:
                    channel_earnings.append({
                        "channel_id": channel_id,
                        "title": channel.title,
                        "thumbnail_url": channel.thumbnail_url,
                        "subscribers": channel.sub_count,
                        "estimated_monthly_earnings_avg": earnings["earnings_monthly"]["avg_usd"],
                        "estimated_monthly_earnings_min": earnings["earnings_monthly"]["min_usd"],
                        "estimated_monthly_earnings_max": earnings["earnings_monthly"]["max_usd"],
                        "confidence": earnings["confidence"],
                        "cpm_avg": earnings["cpm"]["avg"],
                        "cpm_range": f"${earnings['cpm']['min']}-${earnings['cpm']['max']}",
                    })
        channel_earnings.sort(key=lambda x: x["estimated_monthly_earnings_avg"], reverse=True)
        return {
            "channels": channel_earnings[:limit],
            "total_channels": len(channel_earnings),
            "filters": {"country_code": country_code, "limit": limit},
        }
