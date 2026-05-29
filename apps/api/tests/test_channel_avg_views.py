"""Média do canal (YouTube statistics) para pontuação de outlier."""

from app.utils.channel_avg_views import (
    channel_avg_views_from_statistics,
    outlier_multiplier_vs_channel_avg,
    z_score_vs_channel_avg,
)


def test_channel_avg_from_youtube_statistics():
    # UOL-like: bilhões de views, dezenas de milhares de vídeos
    avg = channel_avg_views_from_statistics(12_000_000_000, 60_000)
    assert avg is not None
    assert 150_000 < avg < 250_000


def test_uol_video_near_channel_avg_not_199x():
    avg = channel_avg_views_from_statistics(12_000_000_000, 60_000)
    assert avg is not None
    mult = outlier_multiplier_vs_channel_avg(231_000, avg)
    assert mult is not None
    assert mult < 5.0


def test_z_score_positive_when_above_avg():
    z = z_score_vs_channel_avg(500_000, 200_000)
    assert z is not None and z > 0
