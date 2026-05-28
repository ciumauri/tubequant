"""Classificação video_format short vs long na extração."""

from app.utils.youtube_video_format import (
    classify_youtube_video_format,
    thumbnail_is_vertical,
)


def test_vertical_two_fifteen_is_short():
    """Reel ~2:15 vertical (135s) não deve ir para filtro «só longos»."""
    assert classify_youtube_video_format(
        duration_seconds=135,
        thumbnail_vertical=True,
    ) == "short"


def test_horizontal_twenty_min_is_long():
    assert classify_youtube_video_format(duration_seconds=1200, thumbnail_vertical=False) == "long"


def test_vertical_unknown_duration_is_short():
    assert classify_youtube_video_format(thumbnail_vertical=True) == "short"


def test_thumbnail_vertical_ratio():
    assert thumbnail_is_vertical(360, 640) is True
    assert thumbnail_is_vertical(1280, 720) is False
