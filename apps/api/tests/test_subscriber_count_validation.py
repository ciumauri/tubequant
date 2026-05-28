from app.utils.subscriber_count_validation import (
    coalesce_subscriber_count,
    is_subscriber_count_suspicious_for_views,
)


class TestSubscriberCountValidation:
    def test_sky_news_style_ratio_is_suspicious(self):
        assert is_subscriber_count_suspicious_for_views(10_600, 48_000) is True

    def test_normal_ratio_not_suspicious(self):
        assert is_subscriber_count_suspicious_for_views(9_260_000, 48_000) is False

    def test_coalesce_prefers_api_when_scrape_suspicious(self):
        assert (
            coalesce_subscriber_count(scraped=10_600, api=9_260_000, view_count=48_000) == 9_260_000
        )

    def test_coalesce_keeps_good_scrape(self):
        assert coalesce_subscriber_count(scraped=9_260_000, api=9_300_000, view_count=48_000) == 9_260_000
