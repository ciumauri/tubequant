"""Funções puras do moviepy_stock_broll (sem render nem MoviePy pesado)."""

from __future__ import annotations

from app.video.domain.video_spec import ImageElement
from app.video.infrastructure.moviepy_stock_broll import (
    _FALLBACK_STOCK_QUERY,
    _stock_download_http_timeout,
    _stock_download_max_retries,
    _stock_file_needs_preprocess,
    compact_stock_query_for_api,
    hybrid_scene_uses_stock_clips,
    max_source_duration_for_scene,
    stock_search_query_for_element,
)


def test_max_source_duration_for_scene_caps_by_global_and_scene(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS", "18")
    monkeypatch.setenv("STOCK_BROLL_SOURCE_DURATION_BUFFER_SECONDS", "4")
    monkeypatch.setenv("STOCK_BROLL_MIN_SEARCH_MAX_DURATION_SECONDS", "12")
    # 5+4=9 < piso 12 → teto na pesquisa 12 (evita filtrar todos os clipes stock típicos).
    assert max_source_duration_for_scene(5.0) == 12.0
    assert max_source_duration_for_scene(20.0) == 18.0


def test_max_source_duration_for_scene_above_search_floor_uses_need(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS", "18")
    monkeypatch.setenv("STOCK_BROLL_SOURCE_DURATION_BUFFER_SECONDS", "4")
    monkeypatch.setenv("STOCK_BROLL_MIN_SEARCH_MAX_DURATION_SECONDS", "12")
    # 10+4=14 > piso → min(18,14)=14
    assert max_source_duration_for_scene(10.0) == 14.0


def test_max_source_duration_for_scene_minimum_floor(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS", "18")
    monkeypatch.setenv("STOCK_BROLL_SOURCE_DURATION_BUFFER_SECONDS", "0")
    monkeypatch.setenv("STOCK_BROLL_MIN_SEARCH_MAX_DURATION_SECONDS", "12")
    assert max_source_duration_for_scene(0.1) == 12.0


def test_stock_search_query_uses_explicit_stock_query():
    el = ImageElement(
        src="https://ignored.example/x.jpg",
        stock_query="  drone aerial coast  ",
        position="center-center",
    )
    assert stock_search_query_for_element(el) == "drone aerial coast"


def test_stock_search_query_uuid_slug_uses_fallback():
    el = ImageElement(
        src="550e8400-e29b-41d4-a716-446655440000",
        position="center-center",
    )
    assert stock_search_query_for_element(el) == _FALLBACK_STOCK_QUERY


def test_compact_stock_query_strips_image_prompt_fluff():
    raw = (
        "A person walking in rain. 8k resolution, cinematic lighting, "
        "dramatic contrast, photorealistic, dark tech aesthetic."
    )
    out = compact_stock_query_for_api(raw)
    assert "walking" in out.lower()
    assert "8k" not in out.lower()


def test_stock_search_query_compacts_long_stock_query():
    el = ImageElement(
        src="https://x.com/a.png",
        stock_query="Close-up of hands on keyboard. 8k resolution, cinematic lighting, photorealistic.",
        position="center-center",
    )
    q = stock_search_query_for_element(el)
    assert "hands" in q.lower() or "keyboard" in q.lower()
    assert len(q) <= 230


def test_stock_preprocess_auto_respects_min_mb(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_FFMPEG_PREPROCESS", "auto")
    monkeypatch.setenv("STOCK_BROLL_PREPROCESS_MIN_MB", "80")
    assert _stock_file_needs_preprocess(79 * 1024 * 1024) is False
    assert _stock_file_needs_preprocess(80 * 1024 * 1024) is True


def test_stock_preprocess_off(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_FFMPEG_PREPROCESS", "off")
    assert _stock_file_needs_preprocess(500 * 1024 * 1024) is False


def test_stock_preprocess_always(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_FFMPEG_PREPROCESS", "always")
    assert _stock_file_needs_preprocess(1024) is True


def test_hybrid_scene_uses_stock_on_odd_indices():
    assert hybrid_scene_uses_stock_clips(1) is True
    assert hybrid_scene_uses_stock_clips(2) is False
    assert hybrid_scene_uses_stock_clips(3) is True


def test_stock_download_timeout_defaults(monkeypatch):
    monkeypatch.delenv("STOCK_BROLL_DOWNLOAD_READ_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("STOCK_BROLL_DOWNLOAD_CONNECT_TIMEOUT_SECONDS", raising=False)
    t = _stock_download_http_timeout()
    assert t.read == 1200.0
    assert t.connect == 60.0


def test_stock_download_timeout_env_and_floors(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_DOWNLOAD_READ_TIMEOUT_SECONDS", "90")
    monkeypatch.setenv("STOCK_BROLL_DOWNLOAD_CONNECT_TIMEOUT_SECONDS", "2")
    t = _stock_download_http_timeout()
    assert t.read == 90.0
    assert t.connect == 5.0


def test_stock_download_max_retries_env(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_DOWNLOAD_MAX_RETRIES", "5")
    assert _stock_download_max_retries() == 5
    monkeypatch.setenv("STOCK_BROLL_DOWNLOAD_MAX_RETRIES", "99")
    assert _stock_download_max_retries() == 10
    monkeypatch.setenv("STOCK_BROLL_DOWNLOAD_MAX_RETRIES", "0")
    assert _stock_download_max_retries() == 1


def test_stock_search_query_from_url_path_slug():
    el = ImageElement(
        src="https://cdn.example/media/new-york-skyline-night.jpg",
        position="center-top",
    )
    q = stock_search_query_for_element(el)
    assert "york" in q.lower() or "skyline" in q.lower()
