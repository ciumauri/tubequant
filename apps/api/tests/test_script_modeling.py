"""Testes unitários do pipeline Map-Reduce (segmenter, validator, assembler, pacing)."""

import pytest

from app.script_modeling.domain.entities import TimeChunk, TranscriptSegment
from app.script_modeling.domain.language import normalize_mirror_locale
from app.script_modeling.domain.pacing import (
    compute_wpm,
    count_words,
    duration_minutes_from_sec,
    target_words_for_segment,
)
from app.script_modeling.use_cases.assembler import assemble_final_script
from app.script_modeling.use_cases.segmenter import segment_by_time
from app.script_modeling.use_cases.validator import validate_modeling_density


def _segments_every_30s(num_segments: int, word_per_seg: str = "palavra") -> list[TranscriptSegment]:
    """Gera segmentos de 30s encadeados com texto fixo (para testar janelas de 120s)."""
    out: list[TranscriptSegment] = []
    for i in range(num_segments):
        start = i * 30.0
        end = (i + 1) * 30.0
        out.append(TranscriptSegment(start, end, f"{word_per_seg} {i}"))
    return out


def test_segment_by_time_splits_into_two_minute_windows():
    # 8 * 30s = 240s => espera 2 chunks (0–120s e 120–240s)
    segs = _segments_every_30s(8)
    chunks = segment_by_time(segs, interval_seconds=120.0)
    assert len(chunks) == 2
    assert chunks[0].sequence_index == 0
    assert chunks[0].start_sec == 0.0
    assert chunks[0].end_sec == pytest.approx(120.0)
    assert chunks[1].sequence_index == 1
    assert chunks[1].start_sec == pytest.approx(120.0)
    assert chunks[1].end_sec == pytest.approx(240.0)
    assert chunks[0].word_count_orig > 0
    assert chunks[1].word_count_orig > 0


def test_segment_by_time_empty():
    assert segment_by_time([], 120.0) == []


def test_validate_modeling_density_pass_and_fail():
    orig = " ".join([f"w{i}" for i in range(100)])
    ok_text = " ".join([f"w{i}" for i in range(90)])  # 90% — acima de 85%
    ok, msg = validate_modeling_density(orig, ok_text, tolerance=0.15)
    assert ok is True
    assert "OK" in msg

    short = " ".join([f"w{i}" for i in range(80)])  # 80% — abaixo de 85%
    bad, msg2 = validate_modeling_density(orig, short, tolerance=0.15)
    assert bad is False
    assert "Resumo" in msg2


def test_validate_modeling_density_empty_original():
    ok, _ = validate_modeling_density("", "qualquer coisa", tolerance=0.15)
    assert ok is True


def test_assemble_final_script_orders_and_trims_second_intro():
    c0 = TimeChunk(
        sequence_index=0,
        start_sec=0,
        end_sec=120,
        original_text="a b c",
        modeled_text="Primeiro bloco com conteúdo suficiente aqui.",
        is_validated=True,
    )
    c1 = TimeChunk(
        sequence_index=1,
        start_sec=120,
        end_sec=240,
        original_text="d e f",
        modeled_text="Então, segundo bloco continua a ideia sem repetir gancho.",
        is_validated=True,
    )
    full, status = assemble_final_script(
        [c1, c0], target_word_count=None, output_language="pt-br"
    )
    assert status == "SUCCESS"
    assert "Primeiro bloco" in full
    assert "Então," not in full  # removido na emenda
    assert "segundo bloco" in full.lower()


def test_assemble_final_script_warning_below_target():
    c0 = TimeChunk(
        sequence_index=0,
        start_sec=0,
        end_sec=60,
        original_text="x",
        modeled_text="curto",
        is_validated=True,
    )
    _, status = assemble_final_script(
        [c0], target_word_count=500, tolerance_final=0.10, output_language="pt-br"
    )
    assert status == "WARNING"


def test_normalize_mirror_locale():
    assert normalize_mirror_locale(None) == "en"
    assert normalize_mirror_locale("") == "en"
    assert normalize_mirror_locale("pt-BR") == "pt"
    assert normalize_mirror_locale("en-US") == "en"
    assert normalize_mirror_locale("es") == "es"
    assert normalize_mirror_locale("fr") == "en"


def test_pacing_helpers():
    assert count_words("  a  b  c  ") == 3
    assert compute_wpm(150, 1.0) == 150.0
    assert duration_minutes_from_sec(120.0) == pytest.approx(2.0)
    assert target_words_for_segment(segment_duration_sec=120.0, reference_wpm=150.0) == 300
