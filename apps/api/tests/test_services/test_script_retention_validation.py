"""Testes do validador de retenção pós-LLM (beats PicoClaw × segmentos inline)."""

from app.services.script_retention_validation import validate_script_retention


def _beats_simple():
    return {
        "beats": [
            {"start": 0, "end": 10, "label": "a"},
            {"start": 10, "end": 20, "label": "b"},
        ]
    }


def test_valid_when_words_within_tolerance():
    # 10s × 2.4 wps = 24 target; 20 palavras = ~-17% (warning range for underflow is 30%)
    s = (
        "0:00-0:10 " + "word " * 20 + "\n"
        "0:10-0:20 " + "x " * 20
    )
    r = validate_script_retention(s, _beats_simple(), "pt-BR")
    assert r["skipped"] is False
    assert r["is_valid"] is True
    assert "ERR_OVERFLOW_BEAT" not in r["error_codes"]
    assert len(r["segments"]) == 2


def test_fail_on_overflow():
    # target ~24; 40 words >> 15% over
    s = "0:00-0:10 " + "w " * 40 + "\n" + "0:10-0:20 " + "x " * 5
    r = validate_script_retention(s, _beats_simple(), "pt-BR")
    assert r["is_valid"] is False
    assert "ERR_OVERFLOW_BEAT" in r["error_codes"]
    assert 0 in r["failed_beat_indices"]


def test_beat_count_mismatch():
    s = "0:00-0:10 short text here"
    r = validate_script_retention(s, _beats_simple(), "pt-BR")
    assert "ERR_BEAT_COUNT_MISMATCH" in r["error_codes"]
    assert r["is_valid"] is False


def test_skipped_without_beats():
    assert validate_script_retention("x", None, "pt-BR")["skipped"] is True


def test_structural_production_lines_not_counted_as_orphan_words():
    """Evita falsos ERR_ORPHAN_TEXT por notas/títulos fora dos marcadores mm:ss."""
    noise = "\n".join(f"NOTA DE PRODUÇÃO: linha {i}" for i in range(30))
    body = noise + "\n0:00-0:10 " + ("palavra " * 8)
    r = validate_script_retention(body, _beats_simple(), "pt-BR")
    assert "ERR_ORPHAN_TEXT" not in r["error_codes"]
