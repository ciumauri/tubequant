"""Fase 0: factory e adaptador nulo Meta AI."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from app.integrations.meta_ai_playwright import (
    NullMetaAiAdapter,
    get_meta_ai_generation_port,
)


@dataclass
class _FakeSettings:
    meta_ai_playwright_enabled: bool = False
    meta_ai_storage_state_path: str = ""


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
async def test_factory_phase0_not_implemented(tmp_path):
    state = tmp_path / "state.json"
    state.write_text("{}")
    port = get_meta_ai_generation_port(
        settings=_FakeSettings(
            meta_ai_playwright_enabled=True,
            meta_ai_storage_state_path=str(state),
        )
    )
    assert port.disponivel() is False
    r = await port.gerar_imagem("prompt")
    assert r.ok is False
    assert r.erro_codigo == "meta_ai_not_implemented"


def test_null_adapter_exposes_reason():
    a = NullMetaAiAdapter(erro_codigo="custom")
    assert a.disponivel() is False
