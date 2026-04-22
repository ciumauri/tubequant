"""Fase 0: factory e adaptador nulo Meta AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from unittest.mock import AsyncMock, MagicMock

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
async def test_factory_enabled_without_path_creates_default_storage(tmp_path, monkeypatch):
    """Caminho vazio: usa default (tmp isolado) e cria JSON mínimo."""

    def _default(_s):
        return str(tmp_path / "auto.json")

    monkeypatch.setattr(
        "app.integrations.meta_ai_playwright.storage_state_init.default_meta_ai_playwright_storage_path",
        _default,
    )
    port = get_meta_ai_generation_port(
        settings=_FakeSettings(meta_ai_playwright_enabled=True, meta_ai_storage_state_path="")
    )
    assert isinstance(port, MetaAiPlaywrightAdapter)
    assert port.disponivel() is True
    assert os.path.isfile(tmp_path / "auto.json")


@pytest.mark.asyncio
async def test_factory_enabled_path_missing_file_creates_storage(tmp_path):
    missing = tmp_path / "nope.json"
    assert not missing.is_file()
    port = get_meta_ai_generation_port(
        settings=_FakeSettings(
            meta_ai_playwright_enabled=True,
            meta_ai_storage_state_path=str(missing),
        )
    )
    assert isinstance(port, MetaAiPlaywrightAdapter)
    assert port.disponivel() is True
    assert missing.is_file()
    r = await port.gerar_imagem("x", user_id=None)
    assert r.erro_codigo == "meta_ai_missing_user_context"


@pytest.mark.asyncio
async def test_playwright_adapter_gerar_video_happy_path_mocked(tmp_path, monkeypatch):
    """Sem browser real: Playwright, URL do tile e HTTP download são mockados."""
    state = tmp_path / "s.json"
    state.write_text('{"cookies":[],"origins":[]}')
    sink = MagicMock()
    sink.save_video_path = AsyncMock(return_value="99_scene_mock.mp4")

    triggers = MagicMock()
    triggers.count = AsyncMock(return_value=0)

    composer = MagicMock()
    composer.wait_for = AsyncMock()
    composer.click = AsyncMock()
    composer.fill = AsyncMock()
    composer.input_value = AsyncMock(return_value="um clip")
    composer.inner_text = AsyncMock(return_value="um clip")
    composer.press = AsyncMock()
    composer.first = composer  # _composer_target usa .first (Lexical vs textarea)

    def _locator(sel: str):
        if "select-trigger" in sel:
            return triggers
        if "composer-input" in sel:
            return composer
        if "composer-send-button" in sel:
            m = MagicMock()
            m.count = AsyncMock(return_value=0)
            return m
        m = MagicMock()
        m.count = AsyncMock(return_value=0)
        m.filter = MagicMock(return_value=m)
        m.first = m
        m.click = AsyncMock()
        return m

    page = MagicMock()
    page.goto = AsyncMock()
    page.locator = MagicMock(side_effect=_locator)
    page.evaluate = AsyncMock(return_value=0)

    ctx = MagicMock()
    ctx.new_page = AsyncMock(return_value=page)

    browser = MagicMock()
    browser.new_context = AsyncMock(return_value=ctx)
    browser.close = AsyncMock()

    p_instance = MagicMock()
    p_instance.chromium.launch = AsyncMock(return_value=browser)

    class _PlaywrightCM:
        async def __aenter__(self):
            return p_instance

        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(
        "playwright.async_api.async_playwright",
        lambda: _PlaywrightCM(),
    )

    async def _fast_video_url(_self, _page, _timeout_ms, _before_snap, **kwargs):
        return "https://example.com/video.mp4"

    monkeypatch.setattr(
        MetaAiPlaywrightAdapter,
        "_wait_new_generated_video_url",
        _fast_video_url,
    )

    ad = MetaAiPlaywrightAdapter(str(state), sink, headless=True)

    async def _fake_download(url: str, timeout_s: float):
        path = tmp_path / "dl.mp4"
        path.write_bytes(b"fake")
        return str(path)

    monkeypatch.setattr(
        "app.integrations.meta_ai_playwright.playwright_adapter._download_http_to_tempfile",
        _fake_download,
    )

    r = await ad.gerar_video("um clip", user_id="99")
    assert r.ok is True
    assert r.storage_id == "99_scene_mock.mp4"
    sink.save_video_path.assert_awaited_once()
    args, kwargs = sink.save_video_path.await_args
    assert kwargs.get("user_id") == "99"
    assert os.path.isfile(args[0]) is False


@pytest.mark.asyncio
async def test_playwright_adapter_gerar_video_reference_missing_file(tmp_path):
    state = tmp_path / "s.json"
    state.write_text('{"cookies":[],"origins":[]}')
    ad = MetaAiPlaywrightAdapter(str(state), MagicMock(), headless=True)
    r = await ad.gerar_video("x", user_id="1", reference_paths=["/no/such/file/for-meta-ref.png"])
    assert r.ok is False
    assert r.erro_codigo == "meta_ai_reference_file_missing"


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


def test_diff_pick_new_video_append():
    from app.integrations.meta_ai_playwright.playwright_adapter import _diff_pick_new_video_url

    b = ["https://cdn.example/a.mp4"]
    a = ["https://cdn.example/a.mp4", "https://cdn.example/b.mp4"]
    assert _diff_pick_new_video_url(b, a) == "https://cdn.example/b.mp4"


def test_diff_pick_new_video_prepend():
    from app.integrations.meta_ai_playwright.playwright_adapter import _diff_pick_new_video_url

    b = ["https://cdn.example/old.mp4"]
    a = ["https://cdn.example/new.mp4", "https://cdn.example/old.mp4"]
    assert _diff_pick_new_video_url(b, a) == "https://cdn.example/new.mp4"


def test_diff_pick_new_video_inplace():
    from app.integrations.meta_ai_playwright.playwright_adapter import _diff_pick_new_video_url

    b = ["https://cdn.example/a.mp4", "https://cdn.example/b.mp4"]
    a = ["https://cdn.example/a.mp4", "https://cdn.example/c.mp4"]
    assert _diff_pick_new_video_url(b, a) == "https://cdn.example/c.mp4"


def test_diff_pick_new_video_no_change():
    from app.integrations.meta_ai_playwright.playwright_adapter import _diff_pick_new_video_url

    u = "https://cdn.example/x.mp4?oh=1"
    assert _diff_pick_new_video_url([u], [u]) is None


def test_diff_pick_new_video_empty_before():
    from app.integrations.meta_ai_playwright.playwright_adapter import _diff_pick_new_video_url

    a = ["https://cdn.example/first.mp4"]
    assert _diff_pick_new_video_url([], a) == "https://cdn.example/first.mp4"


def test_diff_pick_append_first_new_index_not_last_tile():
    """Evita after[-1]: sufixo sem canon novo → primeiro índice novo, não o último tile do feed."""
    from app.integrations.meta_ai_playwright.playwright_adapter import _diff_pick_new_video_url

    b = ["https://cdn.example/a.mp4", "https://cdn.example/b.mp4"]
    a = [
        "https://cdn.example/a.mp4",
        "https://cdn.example/b.mp4",
        "https://cdn.example/b.mp4",
        "https://cdn.example/a.mp4",
    ]
    assert _diff_pick_new_video_url(b, a) == "https://cdn.example/b.mp4"


def test_diff_pick_multi_diff_prefers_last_new_canon_when_same_length():
    """Dois slots mudam no mesmo tick: último tile costuma ser o clip novo (lazy-load vem antes)."""
    from app.integrations.meta_ai_playwright.playwright_adapter import _diff_pick_new_video_url

    b = ["https://cdn.example/a.mp4", "https://cdn.example/b.mp4"]
    a = ["https://cdn.example/x.mp4", "https://cdn.example/y.mp4"]
    r = _diff_pick_new_video_url(b, a)
    assert r == "https://cdn.example/y.mp4"


def test_diff_pick_lazy_placeholder_then_new_clip_last_tile():
    from app.integrations.meta_ai_playwright.playwright_adapter import _diff_pick_new_video_url

    b = ["https://cdn.example/a.mp4", "", ""]
    a = ["https://cdn.example/a.mp4", "https://cdn.example/old.mp4", "https://cdn.example/new.mp4"]
    assert _diff_pick_new_video_url(b, a) == "https://cdn.example/new.mp4"


def test_pick_new_video_max_tile_index_prefers_bottom_new_canon():
    from app.integrations.meta_ai_playwright.playwright_adapter import _pick_new_video_url_max_tile_index

    b = ["https://cdn.example/a.mp4", ""]
    a = [
        "https://cdn.example/a.mp4",
        "https://cdn.example/old.mp4",
        "https://cdn.example/new.mp4",
    ]
    assert _pick_new_video_url_max_tile_index(b, a) == "https://cdn.example/new.mp4"


def test_pick_new_video_max_tile_index_second_video_after_first_in_before():
    """2.ª geração: v1 já no snapshot; v2 é o tile mais abaixo."""
    from app.integrations.meta_ai_playwright.playwright_adapter import _pick_new_video_url_max_tile_index

    b = ["https://cdn.example/a.mp4", "https://cdn.example/v1.mp4", ""]
    a = [
        "https://cdn.example/a.mp4",
        "https://cdn.example/v1.mp4",
        "https://cdn.example/v2.mp4",
    ]
    assert _pick_new_video_url_max_tile_index(b, a) == "https://cdn.example/v2.mp4"


def test_meta_trigger_text_looks_like_media_mode_only():
    from app.integrations.meta_ai_playwright.playwright_adapter import (
        _meta_trigger_text_looks_like_media_mode_only,
    )

    assert _meta_trigger_text_looks_like_media_mode_only("Image") is True
    assert _meta_trigger_text_looks_like_media_mode_only("Vídeo") is True
    assert _meta_trigger_text_looks_like_media_mode_only("16 : 9") is False
    assert _meta_trigger_text_looks_like_media_mode_only("Portrait") is False


def test_meta_ai_image_batch_pick_mode_default_first(monkeypatch):
    from app.integrations.meta_ai_playwright.playwright_adapter import _meta_ai_image_batch_pick_mode

    monkeypatch.delenv("META_AI_IMAGE_BATCH_PICK", raising=False)
    assert _meta_ai_image_batch_pick_mode() == "first"
    monkeypatch.setenv("META_AI_IMAGE_BATCH_PICK", "last")
    assert _meta_ai_image_batch_pick_mode() == "last"


def test_compose_meta_image_user_prompt_includes_explicit_aspect():
    from app.integrations.meta_ai_playwright.playwright_adapter import _compose_meta_image_user_prompt

    out = _compose_meta_image_user_prompt("A cat.", "16:9", suffix="")
    assert "A cat." in out
    assert "16:9" in out
    assert "landscape" in out.lower()
    out916 = _compose_meta_image_user_prompt("X", "9:16", suffix="extra")
    assert "X" in out916
    assert "9:16" in out916
    assert out916.endswith("extra")
