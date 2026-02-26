"""Use case: compara dois canais lado a lado."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.ranking import ChannelComparisonResponse, ChannelRankingResponse
from app.services.channel_service import ChannelService
from app.services.ranking_service import RankingService
from app.shared.exceptions import ChannelNotFoundError


def _safe_int(v):
    return int(v) if v is not None else 0


def _build_ranking_response(channel, grade_data: dict, ranking_service: RankingService) -> dict:
    return {
        "channel_id": channel.id,
        "title": channel.title or "",
        "thumbnail_url": channel.thumbnail_url or "",
        "sub_count": _safe_int(channel.sub_count),
        "view_count": _safe_int(channel.view_count),
        "video_count": _safe_int(channel.video_count),
        "category": None,
        "grade": grade_data["grade"],
        "global_rank": 0,
        "category_rank": None,
        "country_rank": None,
        "growth_7d": 0.0,
        "growth_30d": 0.0,
        "estimated_monthly_earnings": ranking_service._estimate_monthly_earnings(
            channel.view_count, channel.video_count
        ),
        "created_at": channel.last_updated.isoformat() if channel.last_updated else "",
    }


class CompareChannelsUseCase:
    def __init__(self, db: Session):
        self._channel_service = ChannelService(db)
        self._ranking_service = RankingService(db)

    def execute(
        self,
        channel1_id: str,
        channel2_id: str,
        user_id: UUID,
    ) -> ChannelComparisonResponse:
        ch1 = self._channel_service.get_channel(channel1_id, user_id)
        ch2 = self._channel_service.get_channel(channel2_id, user_id)
        if not ch1 or not ch2:
            raise ChannelNotFoundError("Um ou ambos os canais não encontrados ou não rastreados")
        grade1 = self._ranking_service.calculate_channel_grade(ch1)
        grade2 = self._ranking_service.calculate_channel_grade(ch2)
        response1 = _build_ranking_response(ch1, grade1, self._ranking_service)
        response2 = _build_ranking_response(ch2, grade2, self._ranking_service)
        comparison = {
            "winner_subscribers": channel1_id if _safe_int(ch1.sub_count) > _safe_int(ch2.sub_count) else channel2_id,
            "winner_views": channel1_id if _safe_int(ch1.view_count) > _safe_int(ch2.view_count) else channel2_id,
            "winner_growth": channel1_id if grade1["score"] > grade2["score"] else channel2_id,
            "winner_grade": channel1_id if grade1["score"] > grade2["score"] else channel2_id,
        }
        return ChannelComparisonResponse(
            channel1=ChannelRankingResponse(**response1),
            channel2=ChannelRankingResponse(**response2),
            comparison=comparison,
        )
