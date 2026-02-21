"""Helper: monta ChannelResponse com crescimento 7d e estimativa de ganhos."""
from app.models.channel import Channel
from app.schemas.channel import ChannelResponse
from app.services.channel_service import ChannelService
from app.services.earnings_estimator import estimate_earnings


def build_channel_response(
    service: ChannelService,
    channel: Channel,
    user_id: str,
    category: str | None = None,
) -> ChannelResponse:
    views_7d: int | None = None
    subs_7d: int | None = None
    growth = service.get_growth_7d(channel.id)
    if growth:
        views_7d, subs_7d = growth
    if views_7d is not None and views_7d > 0:
        monthly_views = int(views_7d * 30 / 7)
        earnings = estimate_earnings(1, monthly_views=monthly_views, category=category)
    else:
        earnings = estimate_earnings(channel.view_count, category=category)
    min_usd = earnings[0] if earnings else None
    max_usd = earnings[1] if earnings else None
    return ChannelResponse(
        id=channel.id,
        user_id=user_id,
        title=channel.title,
        thumbnail_url=channel.thumbnail_url,
        custom_url=channel.custom_url,
        sub_count=channel.sub_count,
        view_count=channel.view_count,
        video_count=channel.video_count,
        avg_views_baseline=channel.avg_views_baseline,
        category=category,
        last_updated=channel.last_updated,
        views_gained_7d=views_7d,
        subscribers_gained_7d=subs_7d,
        estimated_earnings_min_usd=min_usd,
        estimated_earnings_max_usd=max_usd,
    )
