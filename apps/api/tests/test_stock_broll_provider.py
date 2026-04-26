"""Testes do StockBrollProvider (httpx.MockTransport; sem rede)."""

from __future__ import annotations

from unittest.mock import patch

import httpx
import pytest

from app.video.infrastructure.stock_broll_provider import (
    StockBrollProvider,
    _vecteezy_passes_ai_only_client_filter,
)


@pytest.fixture(autouse=True)
def _no_vecteezy_env(monkeypatch):
    monkeypatch.delenv("VECTEEZY_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("VECTEEZY_API_KEY", raising=False)


@pytest.fixture
def stable_provider_order():
    """pexels → pixabay para asserts de fallback previsíveis."""

    def _sort(lst: list) -> None:
        order = {"pexels": 0, "pixabay": 1}
        lst.sort(key=lambda t: order.get(t[0], 9))

    with patch("app.video.infrastructure.stock_broll_provider.random.shuffle", _sort):
        yield


@pytest.mark.asyncio
async def test_find_download_url_pexels_success(monkeypatch, stable_provider_order):
    monkeypatch.setenv("PEXELS_API_KEY", "pk")
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)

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
        prov = StockBrollProvider.from_env()
        hit = await prov.find_download_url(client, "sunset", max_source_duration=20.0)

    assert hit is not None
    assert hit["source"] == "pexels"
    assert hit["url"] == "https://cdn.pexels/v.mp4"
    assert hit["duration"] == 7


@pytest.mark.asyncio
async def test_find_download_url_pixabay_respects_max_duration(monkeypatch, stable_provider_order):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setenv("PIXABAY_API_KEY", "xk")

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
        prov = StockBrollProvider.from_env()
        hit = await prov.find_download_url(client, "city", max_source_duration=18.0)

    assert hit is None


@pytest.mark.asyncio
async def test_find_download_url_fallback_pexels_to_pixabay(monkeypatch, stable_provider_order):
    monkeypatch.setenv("PEXELS_API_KEY", "pk")
    monkeypatch.setenv("PIXABAY_API_KEY", "xk")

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
        prov = StockBrollProvider.from_env()
        hit = await prov.find_download_url(client, "waves", max_source_duration=30.0)

    assert hit is not None
    assert hit["source"] == "pixabay"
    assert hit["url"] == "https://cdn.pix/ok.mp4"


@pytest.mark.asyncio
async def test_any_configured_false_without_env(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    assert StockBrollProvider.from_env().any_configured() is False


@pytest.mark.asyncio
async def test_any_configured_true_with_vecteezy_only(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.setenv("VECTEEZY_ACCOUNT_ID", "12345")
    monkeypatch.setenv("VECTEEZY_API_KEY", "vk")
    assert StockBrollProvider.from_env().any_configured() is True


@pytest.mark.asyncio
async def test_ai_only_vecteezy_env_skips_pixabay_despite_key(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setenv("PIXABAY_API_KEY", "xk")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY", "1")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY_SOURCES", "vecteezy")

    pix_calls: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if "pixabay.com" in str(request.url):
            pix_calls.append(request.url)
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider.from_env()
        hit = await prov.find_download_url(client, "sunset", max_source_duration=30.0)

    assert hit is None
    assert pix_calls == []


@pytest.mark.asyncio
async def test_pixabay_request_includes_content_type_ai_when_enabled(monkeypatch, stable_provider_order):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setenv("PIXABAY_API_KEY", "xk")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY", "1")

    seen: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if "pixabay.com" in str(request.url):
            seen.append(request.url)
            return httpx.Response(
                200,
                json={
                    "hits": [
                        {
                            "id": 9,
                            "duration": 8,
                            "videos": {
                                "large": {
                                    "url": "https://cdn.pix/ai.mp4",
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
        prov = StockBrollProvider.from_env()
        hit = await prov.find_download_url(client, "clock", max_source_duration=30.0)

    assert hit is not None
    assert hit["source"] == "pixabay"
    assert seen and seen[0].params.get("content_type") == "ai"
    assert seen[0].params.get("orientation") == "horizontal"


@pytest.mark.asyncio
async def test_pixabay_omits_content_type_ai_when_disabled(monkeypatch, stable_provider_order):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setenv("PIXABAY_API_KEY", "xk")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY", "0")

    seen: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if "pixabay.com" in str(request.url):
            seen.append(request.url)
            return httpx.Response(
                200,
                json={
                    "hits": [
                        {
                            "id": 10,
                            "duration": 8,
                            "videos": {
                                "large": {
                                    "url": "https://cdn.pix/all.mp4",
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
        prov = StockBrollProvider.from_env()
        hit = await prov.find_download_url(client, "ocean", max_source_duration=30.0)

    assert hit is not None
    assert seen and "content_type" not in seen[0].params


@pytest.mark.parametrize(
    ("res", "expected"),
    [
        ({}, True),
        ({"id": 1}, True),
        ({"ai_generated": True}, True),
        ({"ai_generated": False}, False),
        ({"ai_generated": None}, True),
        ({"ai_generated": "true"}, True),
        ({"ai_generated": "false"}, False),
        ({"ai_generated": 1}, True),
        ({"ai_generated": 0}, False),
    ],
)
def test_vecteezy_ai_only_client_filter(res, expected):
    assert _vecteezy_passes_ai_only_client_filter(res) is expected


@pytest.mark.asyncio
async def test_vecteezy_ai_only_list_ai_generated_no_duration_default(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.setenv("VECTEEZY_ACCOUNT_ID", "1")
    monkeypatch.setenv("VECTEEZY_API_KEY", "vk")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY", "1")
    monkeypatch.delenv("STOCK_BROLL_VECTEEZY_SEARCH_DURATION", raising=False)

    seen: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        u = request.url
        if u.host == "api.vecteezy.com" and str(u.path).rstrip("/").endswith("/resources"):
            seen.append(u)
            return httpx.Response(200, json={"resources": []})
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider.from_env()
        await prov._search_vecteezy(
            client,
            "test",
            orientation="landscape",
            min_width=1280,
            min_height=720,
            min_duration=2.0,
            max_source_duration=12.0,
        )

    assert len(seen) == 1
    assert seen[0].params.get("duration") == "2_120"
    assert seen[0].params.get("orientation") == "horizontal"
    assert seen[0].params.get("ai_generated") in ("true", "True", "1")


@pytest.mark.asyncio
async def test_vecteezy_search_duration_from_env(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.setenv("VECTEEZY_ACCOUNT_ID", "1")
    monkeypatch.setenv("VECTEEZY_API_KEY", "vk")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY", "0")
    monkeypatch.setenv("STOCK_BROLL_VECTEEZY_SEARCH_DURATION", "5_90")

    seen: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        u = request.url
        if u.host == "api.vecteezy.com" and str(u.path).rstrip("/").endswith("/resources"):
            seen.append(u)
            return httpx.Response(200, json={"resources": []})
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider.from_env()
        await prov._search_vecteezy(
            client,
            "test",
            orientation="landscape",
            min_width=1280,
            min_height=720,
            min_duration=2.0,
            max_source_duration=12.0,
        )

    assert len(seen) == 1
    assert seen[0].params.get("duration") == "5_90"
    assert seen[0].params.get("orientation") == "horizontal"


@pytest.mark.asyncio
async def test_vecteezy_search_duration_omit_skips_duration_param(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.setenv("VECTEEZY_ACCOUNT_ID", "1")
    monkeypatch.setenv("VECTEEZY_API_KEY", "vk")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY", "1")
    monkeypatch.setenv("STOCK_BROLL_VECTEEZY_SEARCH_DURATION", "omit")

    seen: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        u = request.url
        if u.host == "api.vecteezy.com" and str(u.path).rstrip("/").endswith("/resources"):
            seen.append(u)
            return httpx.Response(200, json={"resources": []})
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider.from_env()
        await prov._search_vecteezy(
            client,
            "test",
            orientation="landscape",
            min_width=1280,
            min_height=720,
            min_duration=2.0,
            max_source_duration=12.0,
        )

    assert len(seen) == 1
    assert seen[0].params.get("duration") is None
    assert seen[0].params.get("orientation") == "horizontal"


@pytest.mark.asyncio
async def test_vecteezy_not_ai_only_default_duration_orientation(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.setenv("VECTEEZY_ACCOUNT_ID", "1")
    monkeypatch.setenv("VECTEEZY_API_KEY", "vk")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY", "0")
    monkeypatch.delenv("STOCK_BROLL_VECTEEZY_SEARCH_DURATION", raising=False)

    seen: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        u = request.url
        if u.host == "api.vecteezy.com" and str(u.path).rstrip("/").endswith("/resources"):
            seen.append(u)
            return httpx.Response(200, json={"resources": []})
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider.from_env()
        await prov._search_vecteezy(
            client,
            "test",
            orientation="landscape",
            min_width=1280,
            min_height=720,
            min_duration=2.0,
            max_source_duration=12.0,
        )

    assert len(seen) == 1
    assert seen[0].params.get("duration") == "2_120"
    assert seen[0].params.get("orientation") == "horizontal"
    assert seen[0].params.get("ai_generated") is None


@pytest.mark.asyncio
async def test_vecteezy_download_retries_file_size_on_422(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.setenv("VECTEEZY_ACCOUNT_ID", "1")
    monkeypatch.setenv("VECTEEZY_API_KEY", "vk")
    monkeypatch.setenv("STOCK_BROLL_AI_ONLY", "0")

    download_attempts: list[tuple[str, str]] = []

    resource = {
        "id": 31652745,
        "dimensions": {"width": 3840, "height": 2160},
        "file_metadata": {
            "available_file_types": [{"extension": "mp4"}],
            "available_download_sizes": [
                {"id": "small", "width": 1920, "height": 1080},
                {"id": "medium", "width": 3840, "height": 2160},
            ],
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        u = request.url
        if u.host == "api.vecteezy.com" and str(u.path).rstrip("/").endswith("/resources"):
            return httpx.Response(200, json={"resources": [resource]})
        if "/download" in str(u.path):
            fs = u.params.get("file_size")
            ft = u.params.get("file_type")
            download_attempts.append((ft or "", "" if fs is None else fs))
            if fs is None:
                return httpx.Response(422, json={"errors": ["simulate paid-only size"]})
            if fs == "small":
                return httpx.Response(422, json={"errors": ["invalid combination"]})
            return httpx.Response(200, json={"url": "https://cdn.example.com/clip.mp4"})
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov = StockBrollProvider.from_env()
        out = await prov._search_vecteezy(
            client,
            "office",
            orientation="landscape",
            min_width=1280,
            min_height=720,
            min_duration=2.0,
            max_source_duration=120.0,
        )

    assert out is not None
    assert out["url"] == "https://cdn.example.com/clip.mp4"
    assert download_attempts[0] == ("mp4", "")
    assert download_attempts[1] == ("mp4", "small")
    assert download_attempts[2][1] == "medium"


def test_stock_query_variants_truncates_and_adds_fallbacks():
    from app.video.infrastructure.stock_broll_provider import _stock_query_variants

    v = _stock_query_variants("Time passing clock blur financial data overlay")
    assert v[0] == "Time passing clock blur financial data overlay"
    assert "abstract technology" in v
    assert len(v) <= 8
