"""
Testes de integração (sem rede) para ``search_outlier_videos_youtube`` e contrato de ``/api/discovery/videos``.

Mockam ``httpx.AsyncClient`` + ``scrape_channel_subscriber_counts`` para reproduzir falhas que
só apareciam no front (ex.: inscritos ocultos, exclude_music, meta numérica).
"""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.services.youtube_outlier_discovery import search_outlier_videos_youtube


def _video_item(
    vid: str,
    channel_id: str,
    *,
    title: str,
    views: int,
    duration_iso: str,
    category_id: str = "22",
) -> dict:
    return {
        "id": vid,
        "snippet": {
            "channelId": channel_id,
            "title": title,
            "publishedAt": "2025-06-01T12:00:00Z",
            "thumbnails": {"medium": {"url": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"}},
            "categoryId": category_id,
            "description": "",
        },
        "statistics": {"viewCount": str(views)},
        "contentDetails": {"duration": duration_iso},
    }


def _channels_payload(items: list[dict]) -> dict:
    return {"items": items}


@pytest.fixture
def patch_scrape():
    with patch(
        "app.services.youtube_scraper.scrape_channel_subscriber_counts",
        return_value={"UC_HIDDEN": 200},
    ) as m:
        yield m


@pytest.fixture
def patch_async_client_factory():
    """Substitui todos os ``httpx.AsyncClient`` do módulo de discovery por um mock stateful."""

    class _FakeClient:
        def __init__(self, dispatch, **_kwargs):
            self._dispatch = dispatch

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url: str, params=None):
            return self._dispatch(url, params or {})

    def _install(dispatch):
        return patch(
            "app.services.youtube_outlier_discovery.httpx.AsyncClient",
            side_effect=lambda *a, **k: _FakeClient(dispatch, **k),
        )

    return _install


@pytest.mark.integration
def test_chart_mostpopular_hidden_subs_scrape_and_exclude_short_official(
    patch_scrape, patch_async_client_factory
):
    """
    - Dois vídeos no canal com inscritos ocultos na Data API → scrape preenche ratio.
    - Terceiro vídeo: clip com (Official Video) e duração curta → exclude_music remove.
    - Meta: outlier_min_multiplier_applied é float; channels_subscriber_scraped > 0.
    """
    chart_items = [
        _video_item("v_hidden_a", "UC_HIDDEN", title="Vlog interessante", views=80_000, duration_iso="PT15M"),
        _video_item("v_hidden_b", "UC_HIDDEN", title="Outro episódio", views=40_000, duration_iso="PT20M"),
        _video_item("v_clip", "UC_OPEN", title="Pop Song (Official Video)", views=500_000, duration_iso="PT3M30S"),
    ]
    channels_items = [
        {
            "id": "UC_HIDDEN",
            "snippet": {"title": "Canal Growth"},
            "statistics": {},
        },
        {
            "id": "UC_OPEN",
            "snippet": {"title": "Major Label"},
            "statistics": {"subscriberCount": "50000"},
        },
    ]

    def dispatch(url: str, params: dict) -> httpx.Response:
        if "youtube/v3/videos" in url and params.get("chart") == "mostPopular":
            return httpx.Response(200, json={"items": chart_items})
        if "youtube/v3/channels" in url:
            return httpx.Response(200, json=_channels_payload(channels_items))
        return httpx.Response(404, json={"error": {"message": url}})

    with patch_async_client_factory(dispatch):
        out = asyncio.run(
            search_outlier_videos_youtube(
                api_key="AIzaSyDummyKeyForTestsOnly1234567890",
                q=None,
                sort_by="multiplier",
                sort_order="desc",
                recency="all_time",
                content_type="all",
                region_code="BR",
                subscribers_from=None,
                subscribers_to=None,
                views_from=None,
                views_to=None,
                multiplier_from=None,
                multiplier_to=None,
                outliers_only=True,
                offset=0,
                size=50,
                monetization=None,
                revenue_from=None,
                revenue_to=None,
                rpm_from=None,
                rpm_to=None,
                languages=[],
                classification_quality=None,
                classification_is_faceless=None,
                duration_minutes_from=None,
                duration_minutes_to=None,
                exclude_niche_keywords=[],
                exclude_music=True,
            )
        )

    assert out["meta"]["channels_subscriber_scraped"] >= 1
    assert isinstance(out["meta"]["outlier_min_multiplier_applied"], float)
    assert out["meta"]["exclude_music"] is True
    ids = {h["video_id"] for h in out["hits"]}
    assert "v_clip" not in ids, "clip (Official Video) curto devia ser filtrado com exclude_music"
    assert "v_hidden_a" in ids or "v_hidden_b" in ids
    assert out["meta"]["candidates_after_filters"] >= 2
    assert out["pagination"]["total"] >= 1


@pytest.mark.integration
def test_chart_long_mix_title_not_filtered_when_exclude_music(patch_scrape, patch_async_client_factory):
    """Mix longo (>10 min) com palavras de música no título não é removido por exclude_music."""
    chart_items = [
        _video_item(
            "v_long",
            "UC_HIDDEN",
            title="Música Popular — MPB acústico 2 horas",
            views=20_000,
            duration_iso="PT2H5M",
        ),
    ]
    channels_items = [
        {"id": "UC_HIDDEN", "snippet": {"title": "Radio MPB"}, "statistics": {}},
    ]

    def dispatch(url: str, params: dict) -> httpx.Response:
        if "youtube/v3/videos" in url and params.get("chart") == "mostPopular":
            return httpx.Response(200, json={"items": chart_items})
        if "youtube/v3/channels" in url:
            return httpx.Response(200, json=_channels_payload(channels_items))
        return httpx.Response(404, json={"error": {"message": url}})

    with patch_async_client_factory(dispatch):
        out = asyncio.run(
            search_outlier_videos_youtube(
                api_key="AIzaSyDummyKeyForTestsOnly1234567890",
                q=None,
                sort_by="multiplier",
                sort_order="desc",
                recency="all_time",
                content_type="all",
                region_code="BR",
                subscribers_from=None,
                subscribers_to=None,
                views_from=None,
                views_to=None,
                multiplier_from=None,
                multiplier_to=None,
                outliers_only=True,
                offset=0,
                size=50,
                monetization=None,
                revenue_from=None,
                revenue_to=None,
                rpm_from=None,
                rpm_to=None,
                languages=[],
                classification_quality=None,
                classification_is_faceless=None,
                duration_minutes_from=None,
                duration_minutes_to=None,
                exclude_niche_keywords=[],
                exclude_music=True,
            )
        )

    assert any(h["video_id"] == "v_long" for h in out["hits"])


@pytest.mark.integration
def test_search_q_path_enriches_via_videos_list(patch_async_client_factory):
    """Com ``q``: ``search.list`` (sem stats) + ``videos.list`` por id — mesmo padrão da API real."""
    with patch(
        "app.services.youtube_scraper.scrape_channel_subscriber_counts",
        return_value={"UC_SRCH": 2_000},
    ):
        search_json = {
            "items": [
                {
                    "id": {"videoId": "v_s1"},
                    "snippet": {
                        "channelId": "UC_SRCH",
                        "title": "Tutorial completo",
                        "publishedAt": "2025-05-01T10:00:00Z",
                        "thumbnails": {"default": {"url": "http://t"}},
                        "description": "",
                    },
                }
            ],
            "nextPageToken": None,
        }
        full = _video_item(
            "v_s1", "UC_SRCH", title="Tutorial completo", views=50_000, duration_iso="PT18M"
        )

        def dispatch(url: str, params: dict) -> httpx.Response:
            if "youtube/v3/search" in url:
                return httpx.Response(200, json=search_json)
            if "youtube/v3/videos" in url and params.get("id"):
                return httpx.Response(200, json={"items": [full]})
            if "youtube/v3/channels" in url:
                return httpx.Response(
                    200,
                    json=_channels_payload(
                        [{"id": "UC_SRCH", "snippet": {"title": "Canal"}, "statistics": {}}]
                    ),
                )
            return httpx.Response(404, json={"error": {"message": url}})

        with patch_async_client_factory(dispatch):
            out = asyncio.run(
                search_outlier_videos_youtube(
                    api_key="AIzaSyDummyKeyForTestsOnly1234567890",
                    q="python",
                    sort_by="multiplier",
                    sort_order="desc",
                    recency="all_time",
                    content_type="all",
                    region_code="BR",
                    subscribers_from=None,
                    subscribers_to=None,
                    views_from=None,
                    views_to=None,
                    multiplier_from=None,
                    multiplier_to=None,
                    outliers_only=True,
                    offset=0,
                    size=50,
                    monetization=None,
                    revenue_from=None,
                    revenue_to=None,
                    rpm_from=None,
                    rpm_to=None,
                    languages=[],
                    classification_quality=None,
                    classification_is_faceless=None,
                    duration_minutes_from=None,
                    duration_minutes_to=None,
                    exclude_niche_keywords=[],
                    exclude_music=True,
                )
            )

    assert any(h["video_id"] == "v_s1" for h in out["hits"])
    assert out["meta"]["raw_video_candidates"] >= 1


@pytest.mark.integration
@patch(
    "app.api.discovery.get_ordered_enabled_discovery_sources",
    return_value=["youtube_api"],
)
@patch(
    "app.api.discovery.get_resolved_youtube_data_api_key_for_discovery",
    return_value=("fake_youtube_api_key_xx", "user"),
)
@patch("app.api.discovery.search_outlier_videos_youtube", new_callable=AsyncMock)
def test_discovery_videos_response_meta_types(mock_search, _mock_key, _mock_order, client, auth_headers):
    """Contrato JSON: multiplicador aplicado e flags numéricas não podem vir como objeto opaco."""
    mock_search.return_value = {
        "pagination": {"total": 1, "from": 0, "size": 50},
        "hits": [
            {
                "video_id": "x",
                "title": "T",
                "channel_id": "UC",
                "channel_title": "C",
                "thumbnail_url": None,
                "published_at": None,
                "total_views": 1,
                "last_vph": None,
                "is_outlier": True,
                "is_short": False,
                "subscriber_count": 1,
                "views_to_baseline_ratio": 1.0,
            }
        ],
        "meta": {
            "source": "youtube_data_api",
            "outlier_min_multiplier_applied": 2.0,
            "channels_subscriber_scraped": 0,
            "candidates_after_filters": 1,
            "raw_video_candidates": 5,
            "exclude_music": True,
            "sort_requested": "multiplier",
            "sort_applied": "multiplier",
            "ignored_filter_params": [],
        },
    }
    r = client.get("/api/discovery/videos", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    m = body["meta"]["outlier_min_multiplier_applied"]
    assert isinstance(m, (int, float)), f"outlier_min_multiplier_applied deve ser número, veio {type(m)!r}: {m!r}"
    assert body["meta"]["youtube_key_source"] == "user"
