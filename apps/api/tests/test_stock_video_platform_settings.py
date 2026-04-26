"""Merge de stock video (platform_settings + .env)."""

from __future__ import annotations

import pytest

from app.services.stock_video_platform_settings_service import (
    get_stock_video_providers_admin_view,
    merge_stock_video_providers_patch,
    resolve_stock_video_config,
    resolve_stock_video_runtime_config,
    stock_broll_any_configured,
)
from app.video.infrastructure.stock_broll_provider import StockBrollProvider


def test_db_api_key_overrides_env(db_session, monkeypatch):
    monkeypatch.setenv("PEXELS_API_KEY", "from_env")
    merge_stock_video_providers_patch(db_session, {"pexels_api_key": "from_db"})
    r = resolve_stock_video_config(db_session)
    assert r.pexels_key == "from_db"


def test_disabled_source_clears_key_for_provider(db_session, monkeypatch):
    monkeypatch.setenv("PEXELS_API_KEY", "envkey")
    merge_stock_video_providers_patch(
        db_session,
        {"pexels_enabled": False},
    )
    r = resolve_stock_video_config(db_session)
    assert r.pexels_enabled is False
    prov = StockBrollProvider.from_resolved(r)
    assert prov.pexels_key == ""
    assert not prov.any_configured()


def test_empty_api_key_patch_removes_from_db_uses_env(db_session, monkeypatch):
    monkeypatch.setenv("PEXELS_API_KEY", "only_env")
    merge_stock_video_providers_patch(db_session, {"pexels_api_key": "db"})
    merge_stock_video_providers_patch(db_session, {"pexels_api_key": ""})
    r = resolve_stock_video_config(db_session)
    assert r.pexels_key == "only_env"


def test_any_configured_respects_enabled(db_session, monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.delenv("VECTEEZY_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("VECTEEZY_API_KEY", raising=False)
    merge_stock_video_providers_patch(
        db_session,
        {"pexels_enabled": True, "pixabay_api_key": "xb"},
    )
    assert stock_broll_any_configured(db_session)


def test_admin_view_configured_is_credentials_not_toggle(db_session, monkeypatch):
    """Com fontes desligadas, os badges ainda devem refletir chaves/ID presentes."""
    monkeypatch.setenv("PIXABAY_API_KEY", "pix_key")
    monkeypatch.setenv("VECTEEZY_ACCOUNT_ID", "98682")
    monkeypatch.setenv("VECTEEZY_API_KEY", "vz_key")
    merge_stock_video_providers_patch(
        db_session,
        {
            "pexels_enabled": False,
            "pixabay_enabled": False,
            "vecteezy_enabled": False,
            "stock_broll_ai_only": True,
        },
    )
    view = get_stock_video_providers_admin_view(db_session)
    assert view["pixabay_configured"] is True
    assert view["vecteezy_configured"] is True
    assert view["any_source_configured"] is True


def test_ai_only_implicit_enables_pixabay_vecteezy_when_toggles_off(db_session, monkeypatch):
    monkeypatch.setenv("PIXABAY_API_KEY", "pk")
    merge_stock_video_providers_patch(
        db_session,
        {
            "pexels_enabled": False,
            "pixabay_enabled": False,
            "vecteezy_enabled": False,
            "stock_broll_ai_only": True,
        },
    )
    raw = resolve_stock_video_config(db_session)
    assert raw.pixabay_enabled is False
    rt = resolve_stock_video_runtime_config(db_session)
    assert rt.pixabay_enabled is True
    assert stock_broll_any_configured(db_session)


def test_ai_only_implicit_only_vecteezy_skips_pixabay(db_session, monkeypatch):
    monkeypatch.setenv("PIXABAY_API_KEY", "pk")
    monkeypatch.setenv("VECTEEZY_ACCOUNT_ID", "1")
    monkeypatch.setenv("VECTEEZY_API_KEY", "vk")
    merge_stock_video_providers_patch(
        db_session,
        {
            "pexels_enabled": False,
            "pixabay_enabled": False,
            "vecteezy_enabled": False,
            "stock_broll_ai_only": True,
            "ai_only_stock_sources": ["vecteezy"],
        },
    )
    raw = resolve_stock_video_config(db_session)
    assert raw.ai_only_use_pixabay is False
    assert raw.ai_only_use_vecteezy is True
    assert raw.pixabay_enabled is False
    rt = resolve_stock_video_runtime_config(db_session)
    assert rt.pixabay_enabled is False
    assert rt.vecteezy_enabled is True
    assert stock_broll_any_configured(db_session)


def test_admin_view_ai_only_stock_sources(db_session):
    merge_stock_video_providers_patch(db_session, {"ai_only_stock_sources": ["vecteezy"]})
    view = get_stock_video_providers_admin_view(db_session)
    assert view["ai_only_stock_sources"] == ["vecteezy"]


def test_scraper_enabled_sources_merges_with_mixkit(db_session, monkeypatch):
    monkeypatch.delenv("FEATURE_SCRAPER_BROLL", raising=False)
    merge_stock_video_providers_patch(
        db_session,
        {
            "broll_mode": "both",
            "scraper_broll_enabled": True,
            "scraper_enabled_sources": ["mixkit"],
        },
    )
    r = resolve_stock_video_config(db_session)
    assert r.mixkit_enabled is True
    assert r.scraper_enabled_source_ids == ("mixkit",)
    view = get_stock_video_providers_admin_view(db_session)
    assert view["scraper_enabled_sources"] == ["mixkit"]
    assert len(view.get("scraper_source_catalog") or []) >= 1
    merge_stock_video_providers_patch(
        db_session,
        {"scraper_enabled_sources": []},
    )
    r2 = resolve_stock_video_config(db_session)
    assert r2.mixkit_enabled is False
    assert r2.scraper_enabled_source_ids == tuple()


def test_stock_clip_aspect_merge_and_resolve(db_session, monkeypatch):
    monkeypatch.delenv("STOCK_BROLL_CLIP_ASPECT", raising=False)
    r0 = resolve_stock_video_config(db_session)
    assert r0.stock_clip_aspect == "match_output"
    merge_stock_video_providers_patch(db_session, {"stock_clip_aspect": "landscape"})
    r1 = resolve_stock_video_config(db_session)
    assert r1.stock_clip_aspect == "landscape"
    view = get_stock_video_providers_admin_view(db_session)
    assert view["stock_clip_aspect"] == "landscape"
    merge_stock_video_providers_patch(db_session, {"stock_clip_aspect": None})
    r2 = resolve_stock_video_config(db_session)
    assert r2.stock_clip_aspect == "match_output"
