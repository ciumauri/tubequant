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
    "app.api.discovery.resolve_youtube_data_api_key_for_discovery",
    return_value=("fake_youtube_api_key_xx", "user"),
)
@patch("app.api.discovery.search_outlier_videos_youtube", new_callable=AsyncMock)
def test_discovery_videos_ok(mock_search, _mock_key, client, auth_headers, sample_youtube_payload):
    mock_search.return_value = sample_youtube_payload
    r = client.get("/api/discovery/videos", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["meta"]["source"] == "youtube_data_api"
    assert body["meta"]["youtube_key_source"] == "user"
    assert body["pagination"]["total"] == 2
    assert len(body["hits"]) == 1
    mock_search.assert_awaited_once()


@patch(
    "app.api.discovery.resolve_youtube_data_api_key_for_discovery",
    side_effect=ValueError("Nenhuma chave YouTube Data API disponível"),
)
def test_discovery_videos_no_youtube_key(_mock_val, client, auth_headers):
    r = client.get("/api/discovery/videos", headers=auth_headers)
    assert r.status_code == 400
    assert "YouTube" in r.json()["detail"]


def test_discovery_videos_sort_order_invalid(client, auth_headers):
    r = client.get("/api/discovery/videos?sort_order=invalid", headers=auth_headers)
    assert r.status_code == 400
