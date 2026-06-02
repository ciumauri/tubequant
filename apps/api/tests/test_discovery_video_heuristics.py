"""Heurísticas de filtros discovery (faceless, monetização)."""

from app.utils.discovery_video_heuristics import (
    candidate_passes_post_filters,
    classify_faceless_heuristic,
    has_monetization_traces,
    passes_faceless_filter,
    title_channel_looks_faceless,
)


def test_faceless_title():
    assert title_channel_looks_faceless("Top 10 facts about space", "Space Facts Channel")
    assert not title_channel_looks_faceless("My daily vlog in NYC", "Jane Doe Vlogs")


def test_faceless_finance_explained():
    assert title_channel_looks_faceless("How money works", "Finance Explained")
    assert passes_faceless_filter("How money works", "Finance Explained")


def test_classify_faceless_heuristic_ambiguous():
    assert classify_faceless_heuristic("Random video", "BrandXYZ") is None
    assert classify_faceless_heuristic("Daily vlog", "Jane Vlogs") is False


def test_monetization_traces():
    assert has_monetization_traces(
        view_count=50_000,
        duration_seconds=600,
        category_id="22",
        video_format="long",
    )
    assert not has_monetization_traces(
        view_count=100,
        duration_seconds=600,
        category_id="22",
        video_format="long",
    )


def test_post_filters_monetization_and_faceless():
    assert candidate_passes_post_filters(
        title="How money works",
        channel_title="Finance Explained",
        view_count=200_000,
        duration_seconds=900,
        category_id="27",
        video_format="long",
        monetization=True,
        revenue_from=None,
        revenue_to=None,
        rpm_from=None,
        rpm_to=None,
        classification_is_faceless=True,
    )
    assert not candidate_passes_post_filters(
        title="Beach vlog day 3",
        channel_title="Travel Vlogs",
        view_count=200_000,
        duration_seconds=900,
        category_id="19",
        video_format="long",
        monetization=True,
        revenue_from=None,
        revenue_to=None,
        rpm_from=None,
        rpm_to=None,
        classification_is_faceless=True,
    )
