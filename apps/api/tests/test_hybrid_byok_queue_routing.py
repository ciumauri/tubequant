"""Fila BYOK: Groq preferido em tarefas leves; Groq por último em tarefas pesadas."""
import pytest

from app.services.hybrid_llm_service import (
    GROQ_DEFERRED_REQUEST_TYPES,
    GROQ_PREFERRED_REQUEST_TYPES,
    reorder_byok_queue_for_request_type,
)


def _q(providers: list[str]) -> list[dict]:
    return [{"provider": p, "config_id": f"id-{i}", "api_key": "k"} for i, p in enumerate(providers)]


def test_light_puts_groq_first_when_present():
    q = _q(["gemini", "groq", "openai"])
    out = reorder_byok_queue_for_request_type("idea_generation", q)
    assert [c["provider"] for c in out] == ["groq", "gemini", "openai"]


def test_light_no_groq_unchanged_order():
    q = _q(["gemini", "openai"])
    out = reorder_byok_queue_for_request_type("title_generation", q)
    assert [c["provider"] for c in out] == ["gemini", "openai"]


def test_heavy_puts_groq_last():
    q = _q(["groq", "gemini", "openai"])
    out = reorder_byok_queue_for_request_type("script_generation", q)
    assert [c["provider"] for c in out] == ["gemini", "openai", "groq"]


def test_heavy_only_groq_unchanged():
    q = _q(["groq", "groq"])  # dois ids distintos
    q[1]["config_id"] = "id-b"
    out = reorder_byok_queue_for_request_type("script_generation", q)
    assert len(out) == 2
    assert all(c["provider"] == "groq" for c in out)


def test_general_unchanged():
    q = _q(["groq", "gemini"])
    out = reorder_byok_queue_for_request_type("general", q)
    assert [c["provider"] for c in out] == ["groq", "gemini"]


@pytest.mark.parametrize("rt", sorted(GROQ_PREFERRED_REQUEST_TYPES))
def test_all_preferred_types_are_reordered_with_groq(rt: str):
    q = _q(["openai", "groq"])
    out = reorder_byok_queue_for_request_type(rt, q)
    assert out[0]["provider"] == "groq"


@pytest.mark.parametrize("rt", sorted(GROQ_DEFERRED_REQUEST_TYPES))
def test_all_deferred_types_push_groq_last(rt: str):
    q = _q(["groq", "anthropic"])
    out = reorder_byok_queue_for_request_type(rt, q)
    assert [c["provider"] for c in out] == ["anthropic", "groq"]
