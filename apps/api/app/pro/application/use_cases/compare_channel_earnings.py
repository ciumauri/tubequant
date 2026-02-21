"""Use case: compara estimativas de ganhos entre dois canais."""
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService
from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator
from app.shared.exceptions import ChannelNotFoundError


class CompareChannelEarningsUseCase:
    def __init__(self, db: Session):
        self._channel_service = ChannelService(db)
        self._estimator = AdvancedEarningsEstimator(db)

    def execute(
        self,
        user_id: UUID,
        channel1_id: str,
        channel2_id: str,
        country_code: Optional[str] = None,
    ) -> dict:
        user_channels, _ = self._channel_service.list_my_channels(user_id)
        user_channel_ids = {ch.id for ch, _ in user_channels}
        if channel1_id not in user_channel_ids or channel2_id not in user_channel_ids:
            raise ChannelNotFoundError("Um ou ambos os canais não encontrados ou não rastreados")
        earnings1 = self._estimator.estimate_channel_earnings(channel1_id, 30, country_code)
        earnings2 = self._estimator.estimate_channel_earnings(channel2_id, 30, country_code)
        if "error" in earnings1 or "error" in earnings2:
            raise ChannelNotFoundError("Um ou ambos os canais não encontrados ou sem dados de ganhos")
        ch1 = next((ch for ch, _ in user_channels if ch.id == channel1_id), None)
        ch2 = next((ch for ch, _ in user_channels if ch.id == channel2_id), None)

        def _extract(earnings):
            return {
                "earnings_monthly": {
                    "min_usd": float(earnings["earnings_monthly"]["min_usd"]),
                    "max_usd": float(earnings["earnings_monthly"]["max_usd"]),
                    "avg_usd": float(earnings["earnings_monthly"]["avg_usd"]),
                },
                "earnings_annual": {"avg_usd": float(earnings["earnings_annual"]["avg_usd"])},
                "cpm": {
                    "min": float(earnings["cpm"]["min"]),
                    "max": float(earnings["cpm"]["max"]),
                    "avg": float(earnings["cpm"]["avg"]),
                },
                "confidence": str(earnings["confidence"]),
            }

        return {
            "channel1": {
                "channel_id": channel1_id,
                "title": ch1.title if ch1 else "Unknown",
                "earnings": _extract(earnings1),
            },
            "channel2": {
                "channel_id": channel2_id,
                "title": ch2.title if ch2 else "Unknown",
                "earnings": _extract(earnings2),
            },
            "winner": {
                "monthly_earnings": channel1_id if earnings1["earnings_monthly"]["avg_usd"] > earnings2["earnings_monthly"]["avg_usd"] else channel2_id,
                "cpm": channel1_id if earnings1["cpm"]["avg"] > earnings2["cpm"]["avg"] else channel2_id,
                "confidence": channel1_id if earnings1["confidence"] == "alta" and earnings2["confidence"] != "alta" else channel2_id,
            },
            "difference": {
                "monthly_earnings_usd": abs(earnings1["earnings_monthly"]["avg_usd"] - earnings2["earnings_monthly"]["avg_usd"]),
                "cpm_usd": abs(earnings1["cpm"]["avg"] - earnings2["cpm"]["avg"]),
                "annual_earnings_usd": abs(earnings1["earnings_annual"]["avg_usd"] - earnings2["earnings_annual"]["avg_usd"]),
            },
        }
