"""Fase 0: factory e adaptador nulo Meta AI."""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import MagicMock

import pytest

from app.integrations.meta_ai_playwright import (
    MetaAiPlaywrightAdapter,
    NullMetaAiAdapter,
    get_meta_ai_generation_port,
)


@dataclass
class _FakeSettings:
    meta_ai_playwright_enabled: bool = False
    meta_ai_storage_state_path: str = ""
    meta_ai_headless: bool = True
    meta_ai_base_url: str = "https://www.meta.ai/create"


@pytest.mark.asyncio
async def test_factory_disabled_by_default():
    port = get_meta_ai_generation_port(settings=_FakeSettings())
    assert port.disponivel() is False
    r = await port.gerar_imagem("hello")
    assert r.ok is False
    assert r.erro_codigo == "meta_ai_disabled"


@pytest.mark.asyncio
async def test_factory_enabled_without_path():
    port = get_meta_ai_generation_port(
        settings=_FakeSettings(meta_ai_playwright_enabled=True, meta_ai_storage_state_path="")
    )
    assert port.disponivel() is False
    r = await port.gerar_video("clip")
    assert r.ok is False
    assert r.erro_codigo == "meta_ai_missing_storage_state"


@pytest.mark.asyncio
async def test_factory_enabled_path_missing_file(tmp_path):
    missing = tmp_path / "nope.json"
    port = get_meta_ai_generation_port(
        settings=_FakeSettings(
            meta_ai_playwright_enabled=True,
            meta_ai_storage_state_path=str(missing),
        )
    )
    assert port.disponivel() is False
    r = await port.gerar_imagem("x")
    assert r.erro_codigo == "meta_ai_storage_state_not_found"


@pytest.mark.asyncio
async def test_playwright_adapter_video_not_implemented(tmp_path):
    state = tmp_path / "s.json"
    state.write_text('{"cookies":[],"origins":[]}')
    ad = MetaAiPlaywrightAdapter(str(state), MagicMock(), headless=True)
    r = await ad.gerar_video("clip", user_id="1")
    assert r.ok is False
    assert r.erro_codigo == "meta_ai_video_not_implemented"


@pytest.mark.asyncio
async def test_factory_returns_playwright_adapter_when_configured(tmp_path):
    state = tmp_path / "state.json"
    state.write_text('{"cookies":[],"origins":[]}')
    port = get_meta_ai_generation_port(
        settings=_FakeSettings(
            meta_ai_playwright_enabled=True,
            meta_ai_storage_state_path=str(state),
        )
    )
    assert isinstance(port, MetaAiPlaywrightAdapter)
    assert port.disponivel() is True
    r = await port.gerar_imagem("x", user_id=None)
    assert r.ok is False
    assert r.erro_codigo == "meta_ai_missing_user_context"


@pytest.mark.asyncio
async def test_playwright_adapter_rejects_reference_images(tmp_path):
    state = tmp_path / "s.json"
    state.write_text('{"cookies":[],"origins":[]}')
    ad = MetaAiPlaywrightAdapter(str(state), MagicMock(), headless=True)
    r = await ad.gerar_imagem(
        "hi",
        user_id="1",
        reference_paths=["/tmp/a.png"],
    )
    assert r.erro_codigo == "meta_ai_reference_not_supported"


def test_null_adapter_exposes_reason():
    a = NullMetaAiAdapter(erro_codigo="custom")
    assert a.disponivel() is False


@pytest.mark.asyncio
async def test_tubequant_sink_delegates_save_generated_image(monkeypatch):
    from app.integrations.meta_ai_playwright.storage_sink import TubequantMetaStorageSink

    monkeypatch.setattr(
        "app.integrations.meta_ai_playwright.storage_sink.save_generated_image",
        lambda *a, **k: "99_scene_deadbeef0001.jpg",
    )
    sink = TubequantMetaStorageSink()
    rid = await sink.save_image_bytes(
        b"\xff\xd8\xff",
        user_id="99",
        project_id=None,
        content_type="image/jpeg",
    )
    assert rid == "99_scene_deadbeef0001.jpg"
