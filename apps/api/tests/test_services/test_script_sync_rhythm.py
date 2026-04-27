"""Sincronia do guia com retiming quando timestamps são grade fixa."""
from app.services.script_sync import (
    _rebase_sync_guide_timestamps_to_zero,
    calculate_sync_guide_from_aligned_scenes,
)


def test_rebase_shifts_first_scene_to_zero():
    guide = [
        {
            "timestamp": "0:06-0:11",
            "narration": "a",
            "scene_description": "",
            "prompt": "p1",
            "video_prompt": "",
            "duration_secs": 5.0,
        },
        {
            "timestamp": "0:11-0:18",
            "narration": "b",
            "scene_description": "",
            "prompt": "p2",
            "video_prompt": "",
            "duration_secs": 7.0,
        },
    ]
    _rebase_sync_guide_timestamps_to_zero(guide)
    assert guide[0]["timestamp"] == "0:00-0:05"
    assert guide[1]["timestamp"] == "0:05-0:12"


def test_aligned_scenes_uniform_grid_gets_jittered_timeline():
    rows = []
    for i in range(6):
        rows.append(
            {
                "audio_segment": "alpha beta gamma delta epsilon zeta eta theta",
                "scene_description_pt": "cena",
                "scene_prompt_en": f"english prompt number {i} unique text here",
                "timestamp_estimated": f"0:{i * 7:02d}-0:{(i + 1) * 7:02d}",
            }
        )
    guide = calculate_sync_guide_from_aligned_scenes(rows)
    assert len(guide) == 6
    durs: list[float] = []
    for g in guide:
        assert "duration_secs" in g
        durs.append(float(g["duration_secs"]))
    assert max(durs) - min(durs) > 0.5
