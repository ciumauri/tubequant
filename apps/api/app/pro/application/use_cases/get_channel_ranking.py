"""Use case: ranking de canais com filtros."""
from typing import Optional
from sqlalchemy.orm import Session

from app.schemas.ranking import RankingListResponse
from app.services.ranking_service import RankingService


class GetChannelRankingUseCase:
    def __init__(self, db: Session):
        self._service = RankingService(db)

    def execute(
        self,
        user_id: str,
        category: Optional[str] = None,
        country: Optional[str] = None,
        min_subscribers: Optional[int] = None,
        max_subscribers: Optional[int] = None,
        sort_by: str = "subscribers",
        order: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> RankingListResponse:
        effective_category = None if category in (None, "", "Todas") else category
        channels, total = self._service.get_channel_ranking(
            user_id=user_id,
            category=effective_category,
            country=country,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            sort_by=sort_by or "subscribers",
            order=order or "desc",
            limit=limit or 50,
            offset=offset or 0,
        )
        has_more = offset + len(channels) < total
        return RankingListResponse(
            channels=channels,
            total=total,
            has_more=has_more,
            filters_applied={
                "category": category,
                "country": country,
                "min_subscribers": min_subscribers,
                "max_subscribers": max_subscribers,
                "sort_by": sort_by,
                "order": order,
                "limit": limit,
                "offset": offset,
            },
        )
