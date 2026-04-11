"""Testes do StockVideoProvider com HTTP mockado (sem rede)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch
from urllib.parse import urlparse

import pytest

from services.stock_video.stock_provider import StockVideoProvider


def _ok_json(payload: dict) -> MagicMock:
    m = MagicMock()
    m.status_code = 200
    m.json.return_value = payload
    m.raise_for_status = MagicMock()
    return m


def _pexels_video(vid: int, duration: int, files: list[dict]) -> dict:
    return {"id": vid, "duration": duration, "video_files": files}


@pytest.fixture
def shuffle_pexels_pixabay_freepik():
    """Ordem estável: pexels → pixabay → freepik (fallback previsível)."""

    def _sort(steps: list) -> None:
        order = {"pexels": 0, "pixabay": 1, "freepik": 2}
        steps.sort(key=lambda t: order.get(t[0], 9))

    with patch("services.stock_video.stock_provider.random.shuffle", _sort):
        yield


def test_init_requires_at_least_one_key():
    with patch.dict("os.environ", {}, clear=True):
        with pytest.raises(ValueError, match="At least one API key"):
            StockVideoProvider(pexels_key=None, pixabay_key=None, freepik_key=None)


def test_search_video_empty_query_returns_none():
    p = StockVideoProvider(pexels_key="k")
    p._http.get = MagicMock()
    assert p.search_video("  ") is None
    p._http.get.assert_not_called()


def test_pexels_filters_duration_above_max():
    p = StockVideoProvider(pexels_key="k")
    body = {
        "videos": [
            _pexels_video(
                1,
                90,
                [{"link": "https://x/uhd.mp4", "width": 3840, "height": 2160, "fps": 30}],
            )
        ]
    }
    p._http.get = MagicMock(return_value=_ok_json(body))
    assert p.search_video("waves", max_source_duration=18.0) is None


def test_pexels_prefers_hd_tier_over_uhd():
    p = StockVideoProvider(pexels_key="k")
    body = {
        "videos": [
            _pexels_video(
                1,
                10,
                [
                    {"link": "https://x/uhd.mp4", "width": 3840, "height": 2160, "fps": 30},
                    {"link": "https://x/hd.mp4", "width": 1920, "height": 1080, "fps": 30},
                ],
            )
        ]
    }
    p._http.get = MagicMock(return_value=_ok_json(body))
    out = p.search_video("city", max_source_duration=30.0)
    assert out is not None
    assert out["source"] == "pexels"
    assert out["url"] == "https://x/hd.mp4"
    assert out["width"] == 1920


def test_fallback_when_pexels_empty_then_pixabay(shuffle_pexels_pixabay_freepik):
    p = StockVideoProvider(pexels_key="pk", pixabay_key="xb")

    pixabay_body = {
        "hits": [
            {
                "id": 7,
                "duration": 11,
                "videos": {
                    "large": {
                        "url": "https://pix/c.mp4",
                        "width": 1920,
                        "height": 1080,
                    }
                },
            }
        ]
    }

    def side_effect(url, **kwargs):
        if "pexels.com" in url:
            return _ok_json({"videos": []})
        if "pixabay.com" in url:
            return _ok_json(pixabay_body)
        raise AssertionError(f"unexpected url {url}")

    p._http.get = MagicMock(side_effect=side_effect)
    out = p.search_video("forest", max_source_duration=20.0)
    assert out is not None
    assert out["source"] == "pixabay"
    assert out["url"] == "https://pix/c.mp4"
    assert p._http.get.call_count == 2


def test_pixabay_filters_long_duration():
    p = StockVideoProvider(pixabay_key="xb")
    p._http.get = MagicMock(
        return_value=_ok_json(
            {
                "hits": [
                    {
                        "id": 1,
                        "duration": 120,
                        "videos": {
                            "large": {
                                "url": "https://p/l.mp4",
                                "width": 1920,
                                "height": 1080,
                            }
                        },
                    }
                ]
            }
        )
    )
    assert p.search_video("test", max_source_duration=18.0) is None


def test_search_video_cascade_uses_second_query(shuffle_pexels_pixabay_freepik):
    p = StockVideoProvider(pexels_key="pk", pixabay_key="xb")

    def side_effect(url, **kwargs):
        params = kwargs.get("params") or {}
        if "pexels.com" in url:
            q = params.get("query", "")
            if q == "alpha":
                return _ok_json({"videos": []})
            if q == "beta":
                return _ok_json(
                    {
                        "videos": [
                            _pexels_video(
                                2,
                                6,
                                [
                                    {
                                        "link": "https://ok.mp4",
                                        "width": 1920,
                                        "height": 1080,
                                        "fps": 25,
                                    }
                                ],
                            )
                        ]
                    }
                )
        if "pixabay.com" in url:
            return _ok_json({"hits": []})
        raise AssertionError(url)

    p._http.get = MagicMock(side_effect=side_effect)
    out = p.search_video_cascade(["alpha", "beta"], max_source_duration=15.0)
    assert out is not None
    assert out["query"] == "beta"


def test_default_max_source_duration_from_env(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS", "40")
    p = StockVideoProvider(pexels_key="k")
    body = {
        "videos": [
            _pexels_video(
                1,
                35,
                [{"link": "https://x/m.mp4", "width": 1920, "height": 1080, "fps": 30}],
            )
        ]
    }
    p._http.get = MagicMock(return_value=_ok_json(body))
    out = p.search_video("doc", max_source_duration=None)
    assert out is not None
    assert out["duration"] == 35


def test_extract_keywords_includes_bigrams_within_cap():
    p = StockVideoProvider(pexels_key="k")
    kw = p.extract_keywords_from_text("quick brown fox")
    assert "quick" in kw
    assert "quick brown" in kw
    assert len(kw) <= 8


def test_freepik_search_resolves_download_url(shuffle_pexels_pixabay_freepik):
    p = StockVideoProvider(
        pexels_key="pk",
        pixabay_key="xb",
        freepik_key="fk",
    )

    def side_effect(url, **kwargs):
        u = str(url)
        if "api.pexels.com" in u:
            return _ok_json({"videos": []})
        if "pixabay.com" in u:
            return _ok_json({"hits": []})
        if "api.freepik.com" in u:
            path = urlparse(u).path.rstrip("/")
            if path == "/v1/videos":
                return _ok_json({"data": [{"id": 501, "duration": "0:00:09"}]})
            if path == "/v1/videos/501/options/9/download":
                return _ok_json({"data": {"url": "https://dl.freepik/example.mp4"}})
            if path == "/v1/videos/501":
                return _ok_json(
                    {
                        "data": {
                            "options": [
                                {
                                    "active": True,
                                    "container": "mp4",
                                    "width": 1920,
                                    "height": 1080,
                                    "id": 9,
                                }
                            ]
                        }
                    }
                )
        raise AssertionError(f"unexpected {u}")

    p._http.get = MagicMock(side_effect=side_effect)
    out = p.search_video("office", max_source_duration=18.0)
    assert out is not None
    assert out["source"] == "freepik"
    assert out["url"] == "https://dl.freepik/example.mp4"
