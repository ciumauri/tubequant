"""Testes do jitter determinístico do Guia Viral."""
from app.services.editing_rhythm import (
    cumulative_scene_time_bounds,
    format_jittered_fallback_timestamp,
    jitter_duration_seconds_at_index,
    jitter_multiplier_for_row,
)


def test_jitter_duration_stable_per_index():
    a = jitter_duration_seconds_at_index(3)
    b = jitter_duration_seconds_at_index(3)
    assert a == b
    assert 2.4 <= a <= 12.5


def test_consecutive_durations_not_all_equal():
    ds = [jitter_duration_seconds_at_index(i) for i in range(12)]
    assert len(set(ds)) >= 6


def test_fallback_timestamps_monotonic():
    prev_end = -1.0
    for i in range(15):
        label = format_jittered_fallback_timestamp(i)
        assert "-" in label
        start, end = cumulative_scene_time_bounds(i)
        assert start >= prev_end - 0.01
        assert end > start
        prev_end = end


def test_jitter_multiplier_range():
    for i in range(50):
        m = jitter_multiplier_for_row(i)
        assert 0.84 <= m <= 1.2
