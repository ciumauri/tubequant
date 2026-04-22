"""Testes do cliente Google Custom Search (imagens)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest

from app.services.google_custom_search_service import (
    GoogleCustomSearchError,
    GoogleCustomSearchNotConfiguredError,
    is_custom_search_configured,
    search_images,
)


def _patch_settings(monkeypatch, *, key: str, cx: str) -> None:
    monkeypatch.setattr(
        "app.services.google_custom_search_service.settings",
        SimpleNamespace(
            google_custom_search_api_key=key,
            google_custom_search_engine_id=cx,
        ),
    )


@pytest.mark.asyncio
async def test_not_configured_raises(monkeypatch):
    _patch_settings(monkeypatch, key="", cx="")
    with pytest.raises(GoogleCustomSearchNotConfiguredError):
        await search_images(query="cats")


@pytest.mark.asyncio
async def test_empty_query_raises(monkeypatch):
    _patch_settings(monkeypatch, key="k", cx="cx123")
    with pytest.raises(GoogleCustomSearchError, match="vazio"):
        await search_images(query="   ")


@pytest.mark.asyncio
async def test_success_returns_payload(monkeypatch):
    _patch_settings(monkeypatch, key="test-key", cx="cx-test")

    payload = {
        "kind": "customsearch#search",
        "items": [{"title": "A", "link": "https://example.com/a.jpg"}],
        "searchInformation": {"totalResults": "1"},
    }

    mock_resp = httpx.Response(200, json=payload)

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def get(self, url, params=None, timeout=None):
            assert url == "https://www.googleapis.com/customsearch/v1"
            assert params["searchType"] == "image"
            assert params["q"] == "mountain"
            assert params["num"] == 5
            assert params["start"] == 1
            assert params["key"] == "test-key"
            assert params["cx"] == "cx-test"
            return mock_resp

    with patch("app.services.google_custom_search_service.httpx.AsyncClient", FakeClient):
        out = await search_images(query="mountain", num=5, start=1)

    assert out["kind"] == "customsearch#search"
    assert len(out["items"]) == 1


@pytest.mark.asyncio
async def test_api_error_body_raises(monkeypatch):
    _patch_settings(monkeypatch, key="k", cx="cx")

    mock_resp = httpx.Response(
        200,
        json={"error": {"code": 429, "message": "Quota exceeded"}},
    )

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def get(self, url, params=None, timeout=None):
            return mock_resp

    with patch("app.services.google_custom_search_service.httpx.AsyncClient", FakeClient):
        with pytest.raises(GoogleCustomSearchError, match="Quota exceeded"):
            await search_images(query="x")


def test_is_custom_search_configured(monkeypatch):
    _patch_settings(monkeypatch, key="a", cx="b")
    assert is_custom_search_configured() is True
    _patch_settings(monkeypatch, key="", cx="b")
    assert is_custom_search_configured() is False
