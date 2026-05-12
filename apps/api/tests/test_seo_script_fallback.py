"""Testes do fallback determinístico SEO (sem LLM)."""

import pytest

from app.services.seo_script_fallback import (
    build_script_fallback_seo_kit,
    _pick_primary_keyword,
    _tags_csv,
)
from app.core.entities.seo_kit import SeoKit


def test_build_script_fallback_produces_valid_seo_kit():
    text = (
        "Digital marketing remains the cornerstone of online business growth. "
        "We explore social media strategies and content creation in depth. "
        "Search engine optimization helps you rank higher on Google. "
        "These digital marketing techniques have helped thousands of entrepreneurs. "
        "First we cover social media marketing with real examples from campaigns."
    ) * 3

    kit = build_script_fallback_seo_kit(text, video_duration_seconds=180.0)
    assert isinstance(kit, SeoKit)
    assert kit.extraction_source == "script_fallback"
    assert kit.primary_keyword
    assert len(kit.viral_titles) == 3
    assert "you'll learn" in kit.youtube_description.lower()
    assert kit.tags
    assert "0:00" in kit.chapters or kit.chapters.startswith("0:")
    assert len(kit.hashtags) >= 3


def test_pick_primary_keyword_prefers_bigram():
    text = (
        "The quantum computing revolution is changing everything. "
        "Quantum computing applications span finance and chemistry. "
        "Learn quantum computing step by step in this guide."
    )
    kw = _pick_primary_keyword(text)
    assert "quantum" in kw.lower()
    assert "computing" in kw.lower()


def test_tags_csv_includes_primary():
    text = "machine learning pipelines automate feature engineering for production models " * 5
    primary = "machine learning"
    tags = _tags_csv(text, primary)
    assert "machine learning" in tags.lower() or "machine" in tags.lower()
