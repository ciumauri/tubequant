"""Heurística Shorts por snippet (sem duração)."""
from app.services.youtube_outlier_discovery import _snippet_indicates_youtube_shorts


def test_not_short_three_minute_music_style_title():
    sn = {"title": "Artist - Song Name (Official Music Video)", "description": "Stream now"}
    assert _snippet_indicates_youtube_shorts(sn) is False


def test_not_short_under_60s_without_hashtag():
    sn = {"title": "Trailer 45 seconds", "description": "HD 16:9"}
    assert _snippet_indicates_youtube_shorts(sn) is False


def test_shorts_hashtag_in_title():
    sn = {"title": "My clip #Shorts", "description": ""}
    assert _snippet_indicates_youtube_shorts(sn) is True


def test_short_hashtag_start_description():
    sn = {"title": "Daily", "description": "#short\nmore text"}
    assert _snippet_indicates_youtube_shorts(sn) is True


def test_bracket_shorts_in_title():
    sn = {"title": "[Shorts] Quick tip", "description": ""}
    assert _snippet_indicates_youtube_shorts(sn) is True
