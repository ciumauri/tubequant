"""Normalização de queries para discovery_query_popularity (dedupe seed)."""

from app.repositories.discovery_query_popularity_repository import normalize_discovery_query


def test_normalize_trims_case_whitespace():
    assert normalize_discovery_query("  Python ") == "python"
    assert normalize_discovery_query("PYTHON") == "python"


def test_normalize_collapses_internal_spaces():
    assert normalize_discovery_query("como   vender") == "como vender"


def test_normalize_nfkc_fullwidth():
    # Letra latin fullwidth → forma compatível (útil em colagens de IME).
    assert normalize_discovery_query("\uff34\uff45\uff53\uff54") == "test"


def test_normalize_strips_zero_width():
    zws = "\u200b"
    assert normalize_discovery_query(f"surf{zws}photos") == "surfphotos"


def test_normalize_rejects_short_or_empty():
    assert normalize_discovery_query("") is None
    assert normalize_discovery_query(" ") is None
    assert normalize_discovery_query("a") is None


def test_normalize_caps_length():
    long_q = "x" * 300
    out = normalize_discovery_query(long_q)
    assert out is not None and len(out) == 256
