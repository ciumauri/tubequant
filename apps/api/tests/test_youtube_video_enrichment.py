"""Enriquecimento videos.list + merge com scraper."""

from unittest.mock import MagicMock, patch

from app.services.youtube_video_enrichment import (
    enrich_raw_videos_list,
    merge_metadata_into_raw_video,
)


def test_merge_metadata_sets_format_from_duration_and_vertical():
    raw = {
        "video_id": "abc123",
        "title": "Clip vertical",
        "duration_seconds": 135,
        "thumbnail_width": 360,
        "thumbnail_height": 640,
    }
    meta = {
        "duration_seconds": 135,
        "view_count": 50_000,
        "category_id": "25",
        "video_format": "short",
        "is_short": True,
        "thumbnail_vertical": True,
    }
    out = merge_metadata_into_raw_video(raw, meta)
    assert out["video_format"] == "short"
    assert out["is_short"] is True
    assert out["duration_seconds"] == 135
    assert out["category_id"] == "25"
    assert out["view_count"] == 50_000


@patch("app.services.youtube_video_enrichment.fetch_videos_metadata_batch")
def test_enrich_raw_calls_api_when_key_present(mock_fetch: MagicMock):
    mock_fetch.return_value = {
        "vid1": {
            "duration_seconds": 90,
            "video_format": "short",
            "is_short": True,
            "thumbnail_vertical": True,
            "view_count": 1000,
        }
    }
    raw = [{"video_id": "vid1", "title": "T", "duration_seconds": None}]
    out = enrich_raw_videos_list(raw, "fake-api-key-1234567890")
    assert len(out) == 1
    assert out[0]["video_format"] == "short"
    assert out[0]["duration_seconds"] == 90
    mock_fetch.assert_called_once()


def test_enrich_raw_without_api_normalizes_scraper_duration():
    raw = [
        {
            "video_id": "x",
            "duration_seconds": 120,
            "thumbnail_width": 720,
            "thumbnail_height": 1280,
        }
    ]
    out = enrich_raw_videos_list(raw, None)
    assert out[0]["video_format"] == "short"
