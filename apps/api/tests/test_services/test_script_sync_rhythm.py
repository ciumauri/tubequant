"""Sincronia do guia com retiming quando timestamps são grade fixa."""
from app.services.script_sync import calculate_sync_guide_from_aligned_scenes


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
