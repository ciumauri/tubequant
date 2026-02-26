"""Use case: recomendações de canais por nicho (Discovery)."""
from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.utils.youtube_api import validate_user_youtube_api_key
from app.services.channel_discovery import search_channels_by_keyword


class GetChannelRecommendationsUseCase:
    def __init__(self, db: Session):
        self._db = db

    async def execute(
        self,
        user: User,
        niche: str,
        min_subscribers: int = 10000,
        max_subscribers: Optional[int] = None,
        country: str = "BR",
        top_n: int = 10,
    ) -> List[dict]:
        api_key = validate_user_youtube_api_key(self._db, user)
        results = await search_channels_by_keyword(
            keyword=niche,
            max_results=20,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            country=country,
            api_key=api_key,
        )
        for channel in results:
            sub_count = channel.get("subscriber_count") or 1
            views_per_subscriber = (channel.get("total_views") or 0) / sub_count
            recommendation_score = min(100, views_per_subscriber * 10)
            if (channel.get("video_count") or 0) > 100:
                recommendation_score += 10
            elif (channel.get("video_count") or 0) > 50:
                recommendation_score += 5
            channel["recommendation_score"] = round(recommendation_score, 2)
        results.sort(key=lambda x: x.get("recommendation_score", 0), reverse=True)
        return results[:top_n]
