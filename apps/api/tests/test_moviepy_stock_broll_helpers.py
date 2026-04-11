"""Funções puras do moviepy_stock_broll (sem render nem MoviePy pesado)."""

from __future__ import annotations

from app.video.domain.video_spec import ImageElement
from app.video.infrastructure.moviepy_stock_broll import (
    _FALLBACK_STOCK_QUERY,
    max_source_duration_for_scene,
    stock_search_query_for_element,
)


def test_max_source_duration_for_scene_caps_by_global_and_scene(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS", "18")
    monkeypatch.setenv("STOCK_BROLL_SOURCE_DURATION_BUFFER_SECONDS", "4")
    assert max_source_duration_for_scene(5.0) == 9.0
    assert max_source_duration_for_scene(20.0) == 18.0


def test_max_source_duration_for_scene_minimum_floor(monkeypatch):
    monkeypatch.setenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS", "18")
    monkeypatch.setenv("STOCK_BROLL_SOURCE_DURATION_BUFFER_SECONDS", "0")
    assert max_source_duration_for_scene(0.1) >= 2.0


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


def test_stock_search_query_from_url_path_slug():
    el = ImageElement(
        src="https://cdn.example/media/new-york-skyline-night.jpg",
        position="center-top",
    )
    q = stock_search_query_for_element(el)
    assert "york" in q.lower() or "skyline" in q.lower()
