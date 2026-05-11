"""Reescala de timestamps do Motor F para duração real da narração."""
from app.services.script_sync import rescale_visual_scenes_timestamps_to_total_duration


def test_rescale_stretches_timeline_to_target():
    scenes = [
        {
            "timestamp_estimated": "0:00-5:00",
            "audio_segment": "a",
            "scene_prompt_en": "p1",
        },
        {
            "timestamp_estimated": "5:00-10:00",
            "audio_segment": "b",
            "scene_prompt_en": "p2",
        },
    ]
    out = rescale_visual_scenes_timestamps_to_total_duration(scenes, 615.0)
    assert len(out) == 2
    last_ts = out[-1]["timestamp_estimated"]
    assert last_ts.endswith("-10:15") or "10:14" in last_ts or "10:15" in last_ts
    # 600s span → 615s: segunda cena ~metade superior
    assert out[0]["timestamp_estimated"].startswith("0:00")


def test_rescale_idempotent_when_already_matching_span():
    scenes = [
        {
            "timestamp_estimated": "0:00-5:00",
            "audio_segment": "a",
            "scene_prompt_en": "p1",
        },
    ]
    once = rescale_visual_scenes_timestamps_to_total_duration(scenes, 300.0)
    twice = rescale_visual_scenes_timestamps_to_total_duration(once, 300.0)
    assert once[0]["timestamp_estimated"] == twice[0]["timestamp_estimated"]
