"""Testes do StockBrollProvider (httpx.MockTransport; sem rede)."""

from __future__ import annotations

from unittest.mock import patch

import httpx
import pytest

from app.video.infrastructure.stock_broll_provider import StockBrollProvider


@pytest.fixture
def stable_provider_order():
    """pexels → pixabay → freepik para asserts de fallback previsíveis."""

    def _sort(lst: list) -> None:
        order = {"pexels": 0, "pixabay": 1, "freepik": 2}
        lst.sort(key=lambda t: order.get(t[0], 9))

    with patch("app.video.infrastructure.stock_broll_provider.random.shuffle", _sort):
        yield


@pytest.mark.asyncio
async def test_find_download_url_pexels_success(monkeypatch, stable_provider_order):
    monkeypatch.setenv("PEXELS_API_KEY", "pk")
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.delenv("FREEPIK_API_KEY", raising=False)

    def handler(request: httpx.Request) -> httpx.Response:
        if "api.pexels.com" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "videos": [
                        {
                            "id": 77,
                            "duration": 7,
                            "video_files": [
                                {
                                    "link": "https://cdn.pexels/v.mp4",
                                    "width": 1920,
                                    "height": 1080,
                                }
                            ],
                        }
                    ]
                },
            )
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider()
        hit = await prov.find_download_url(client, "sunset", max_source_duration=20.0)

    assert hit is not None
    assert hit["source"] == "pexels"
    assert hit["url"] == "https://cdn.pexels/v.mp4"
    assert hit["duration"] == 7


@pytest.mark.asyncio
async def test_find_download_url_pixabay_respects_max_duration(monkeypatch, stable_provider_order):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setenv("PIXABAY_API_KEY", "xk")
    monkeypatch.delenv("FREEPIK_API_KEY", raising=False)

    def handler(request: httpx.Request) -> httpx.Response:
        if "pixabay.com" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "hits": [
                        {
                            "id": 1,
                            "duration": 400,
                            "videos": {
                                "large": {
                                    "url": "https://cdn.pix/long.mp4",
                                    "width": 1920,
                                    "height": 1080,
                                }
                            },
                        }
                    ]
                },
            )
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider()
        hit = await prov.find_download_url(client, "city", max_source_duration=18.0)

    assert hit is None


@pytest.mark.asyncio
async def test_find_download_url_fallback_pexels_to_pixabay(monkeypatch, stable_provider_order):
    monkeypatch.setenv("PEXELS_API_KEY", "pk")
    monkeypatch.setenv("PIXABAY_API_KEY", "xk")
    monkeypatch.delenv("FREEPIK_API_KEY", raising=False)

    def handler(request: httpx.Request) -> httpx.Response:
        u = str(request.url)
        if "api.pexels.com" in u:
            return httpx.Response(200, json={"videos": []})
        if "pixabay.com" in u:
            return httpx.Response(
                200,
                json={
                    "hits": [
                        {
                            "id": 2,
                            "duration": 8,
                            "videos": {
                                "large": {
                                    "url": "https://cdn.pix/ok.mp4",
                                    "width": 1920,
                                    "height": 1080,
                                }
                            },
                        }
                    ]
                },
            )
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider()
        hit = await prov.find_download_url(client, "waves", max_source_duration=30.0)

    assert hit is not None
    assert hit["source"] == "pixabay"
    assert hit["url"] == "https://cdn.pix/ok.mp4"


@pytest.mark.asyncio
async def test_find_download_url_freepik_skips_long_clip(monkeypatch, stable_provider_order):
    monkeypatch.setenv("PEXELS_API_KEY", "pk")
    monkeypatch.setenv("PIXABAY_API_KEY", "xk")
    monkeypatch.setenv("FREEPIK_API_KEY", "fk")

    def handler(request: httpx.Request) -> httpx.Response:
        u = str(request.url)
        path = httpx.URL(u).path.rstrip("/")
        if "api.pexels.com" in u:
            return httpx.Response(200, json={"videos": []})
        if "pixabay.com" in u:
            return httpx.Response(200, json={"hits": []})
        if "api.freepik.com" in u:
            if path == "/v1/videos":
                return httpx.Response(
                    200,
                    json={
                        "data": [
                            {"id": 1, "duration": "0:05:00"},
                            {"id": 2, "duration": "0:00:08"},
                        ]
                    },
                )
            if path == "/v1/videos/2/options/3/download":
                return httpx.Response(200, json={"data": {"url": "https://dl.fp/short.mp4"}})
            if path == "/v1/videos/2":
                return httpx.Response(
                    200,
                    json={
                        "data": {
                            "options": [
                                {
                                    "active": True,
                                    "container": "mp4",
                                    "width": 1920,
                                    "height": 1080,
                                    "id": 3,
                                }
                            ]
                        }
                    },
                )
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider()
        hit = await prov.find_download_url(client, "abstract", max_source_duration=18.0)

    assert hit is not None
    assert hit["source"] == "freepik"
    assert hit["id"] == 2
    assert hit["url"] == "https://dl.fp/short.mp4"


@pytest.mark.asyncio
async def test_any_configured_false_without_env(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.delenv("FREEPIK_API_KEY", raising=False)
    assert StockBrollProvider().any_configured() is False
