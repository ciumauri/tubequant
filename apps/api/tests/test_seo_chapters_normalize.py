"""Testes da normalização de capítulos SEO (duração do vídeo)."""

import pytest

from app.services.seo_chapters_normalize import (
    estimate_duration_seconds_from_script,
    normalize_chapters_for_video_duration,
    parse_timestamp_to_seconds,
)


def test_parse_timestamp_to_seconds():
    assert parse_timestamp_to_seconds("0:00") == 0
    assert parse_timestamp_to_seconds("3:00") == 180
    assert parse_timestamp_to_seconds("1:05:30") == 3930


def test_normalize_scales_when_llm_exceeds_duration():
    raw = (
        "0:00 Intro\n"
        "1:30 A\n"
        "3:00 B\n"
        "4:30 C\n"
        "6:00 D"
    )
    out = normalize_chapters_for_video_duration(raw, 180.0)
    lines = [ln for ln in out.splitlines() if ln.strip()]
    assert lines, out
    last_ts = lines[-1].split()[0]
    m, s = last_ts.split(":")
    assert int(m) * 60 + int(s) <= 180


def test_estimate_duration_from_script_clamped():
    short = "word " * 5
    d = estimate_duration_seconds_from_script(short)
    assert d == 30.0


@pytest.mark.parametrize("cap", [60.0, 180.0])
def test_normalize_never_exceeds_cap(cap: float):
    chapters = "0:00 A\n10:00 B\n20:00 C"
    out = normalize_chapters_for_video_duration(chapters, cap)
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        ts = line.split()[0]
        sec = parse_timestamp_to_seconds(ts)
        assert sec is not None
        assert sec <= cap + 1  # arredondamento
