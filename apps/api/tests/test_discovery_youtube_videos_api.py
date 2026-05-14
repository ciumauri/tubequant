"""Testes para GET /api/discovery/videos (YouTube Data API, sem leitura de vídeos/canais na BD)."""
from unittest.mock import AsyncMock, patch

import pytest


@pytest.fixture
def sample_youtube_payload():
    return {
        "pagination": {"total": 2, "from": 0, "size": 20},
        "hits": [
            {
                "video_id": "vid1",
                "title": "Test",
                "channel_id": "UCx",
                "channel_title": "Ch",
                "thumbnail_url": "https://i.ytimg.com/vi/vid1/default.jpg",
                "published_at": "2025-01-01T00:00:00Z",
                "total_views": 100_000,
                "last_vph": None,
                "is_outlier": True,
                "is_short": False,
                "subscriber_count": 50_000,
                "views_to_baseline_ratio": 5.0,
            }
        ],
        "meta": {
            "source": "youtube_data_api",
            "index_scope": "youtube_live",
            "max_videos_per_channel": 4,
            "sort_requested": "multiplier",
            "sort_applied": "multiplier",
            "ignored_filter_params": [],
        },
    }


@patch(
    "app.api.discovery.get_ordered_enabled_discovery_sources",
    return_value=["youtube_api"],
)
@patch(
    "app.api.discovery.get_resolved_youtube_data_api_key_for_discovery",
    return_value=("fake_youtube_api_key_xx", "user"),
)
@patch("app.api.discovery.search_outlier_videos_youtube", new_callable=AsyncMock)
def test_discovery_videos_ok(mock_search, _mock_key, _mock_order, client, auth_headers, sample_youtube_payload):
    mock_search.return_value = sample_youtube_payload
    r = client.get("/api/discovery/videos", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["meta"]["source"] == "youtube_data_api"
    assert body["meta"]["youtube_key_source"] == "user"
    assert body["meta"]["discovery_source_used"] == "youtube_api"
    assert body["pagination"]["total"] == 2
    assert len(body["hits"]) == 1
    mock_search.assert_awaited_once()
    call_kw = mock_search.await_args.kwargs
    assert call_kw.get("exclude_music") is True


@patch(
    "app.api.discovery.get_ordered_enabled_discovery_sources",
    return_value=["youtube_api"],
)
@patch(
    "app.api.discovery.get_resolved_youtube_data_api_key_for_discovery",
    return_value=("fake_youtube_api_key_xx", "user"),
)
@patch("app.api.discovery.search_outlier_videos_youtube", new_callable=AsyncMock)
def test_discovery_videos_exclude_music_false(mock_search, _mock_key, _mock_order, client, auth_headers, sample_youtube_payload):
    mock_search.return_value = sample_youtube_payload
    r = client.get("/api/discovery/videos?exclude_music=false", headers=auth_headers)
    assert r.status_code == 200
    assert mock_search.await_args.kwargs.get("exclude_music") is False


@patch(
    "app.api.discovery.get_ordered_enabled_discovery_sources",
    return_value=["youtube_api", "ytdlp"],
)
@patch(
    "app.api.discovery.get_resolved_youtube_data_api_key_for_discovery",
    return_value=None,
)
@patch(
    "app.services.youtube_scraper.scrape_channel_subscriber_counts",
    return_value={"UCZZZ": 5_000},
)
@patch(
    "app.services.youtube_outlier_scraper_fallback.scrape_youtube_search",
    return_value=[
        {
            "video_id": "vid_scrape_1",
            "title": "Teste outlier scrape",
            "view_count_text": "100.000 views",
            "channel_title": "Canal Z",
            "channel_id": "UCZZZ",
            "thumbnail_url": "https://i.ytimg.com/vi/vid_scrape_1/mqdefault.jpg",
            "is_short": False,
            "published_time_text": "há 1 dia",
        }
    ],
)
def test_discovery_videos_fallback_scraper_when_no_youtube_key(
    _mock_scrape, _mock_subs, _mock_key, _mock_order, client, auth_headers
):
    """Sem Data API: mesmo fluxo que o Explorador (raspagem + inscritos), HTTP 200."""
    r = client.get("/api/discovery/videos", headers=auth_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["meta"]["source"] == "youtube_scraper"
    assert body["meta"]["youtube_key_source"] == "scraper_fallback"
    assert body["meta"]["discovery_source_used"] == "ytdlp"
    assert len(body["hits"]) >= 1
    assert body["hits"][0]["video_id"] == "vid_scrape_1"


def test_discovery_videos_sort_order_invalid(client, auth_headers):
    r = client.get("/api/discovery/videos?sort_order=invalid", headers=auth_headers)
    assert r.status_code == 400


@patch(
    "app.api.discovery.get_ordered_enabled_discovery_sources",
    return_value=["youtube_api"],
)
@patch(
    "app.api.discovery.get_resolved_youtube_data_api_key_for_discovery",
    return_value=None,
)
def test_discovery_videos_503_when_only_youtube_api_and_no_key(
    _mock_key, _mock_order, client, auth_headers
):
    r = client.get("/api/discovery/videos", headers=auth_headers)
    assert r.status_code == 503
    assert "youtube_api" in r.json().get("detail", "").lower()
