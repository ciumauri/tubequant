"""Use case: análise detalhada do canal (métricas + analytics)."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService
from app.services.earnings_estimator import estimate_earnings
from app.services.youtube_analytics_service import get_channel_analytics_summary
from app.models.user import User
from app.shared.exceptions import ChannelNotFoundError


class GetChannelAnalysisUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)
        self._db = db

    def execute(self, channel_id: str, current_user: User) -> dict:
        user_channels, _ = self._service.list_my_channels(current_user.id)
        channel = None
        for ch, _ in user_channels:
            if ch.id == channel_id:
                channel = ch
                break
        if not channel:
            raise ChannelNotFoundError("Canal não encontrado ou não rastreado")
        growth = self._service.get_growth_7d(channel.id)
        views_7d, subs_7d = growth if growth else (None, None)
        earnings = estimate_earnings(channel.view_count)
        analysis = {
            "channel": {
                "id": channel.id,
                "title": channel.title,
                "thumbnail_url": channel.thumbnail_url,
                "sub_count": channel.sub_count,
                "view_count": channel.view_count,
                "video_count": channel.video_count,
                "avg_views_baseline": channel.avg_views_baseline,
                "last_updated": channel.last_updated,
                "views_gained_7d": views_7d,
                "subscribers_gained_7d": subs_7d,
                "estimated_earnings_min_usd": earnings[0] if earnings else None,
                "estimated_earnings_max_usd": earnings[1] if earnings else None,
            },
            "analytics": None,
            "message": None,
        }
        try:
            analytics = get_channel_analytics_summary(current_user, self._db, last_days=30)
            if analytics.get("channelId") == channel_id:
                analysis["analytics"] = analytics
                analysis["message"] = "Analytics detalhados disponíveis (seu próprio canal)"
            else:
                analysis["message"] = "Analytics detalhados disponíveis apenas para seu próprio canal do YouTube"
        except Exception as e:
            analysis["message"] = f"Analytics não disponíveis: {str(e)}"
        return analysis
