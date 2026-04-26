"""
Testes do pipeline stock (services/stock_video): roteiro → cenas, estatísticas.
Sem chamadas a Pexels/Pixabay nem FFmpeg (unitários).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from services.stock_video.scene_generator import Scene, SceneGenerator


def test_scene_to_dict_roundtrip_fields():
    s = Scene(1, "Intro hook", 5.5)
    s.video_source = "stock"
    s.stock_video_id = "abc"
    d = s.to_dict()
    assert d["scene_number"] == 1
    assert d["narration"] == "Intro hook"
    assert d["duration"] == 5.5
    assert d["video_source"] == "stock"
    assert d["stock_video_id"] == "abc"


def test_generate_scenes_from_script_parses_segments(tmp_path: Path):
    script = {
        "segments": [
            {"text": "First line", "duration": 3},
            {"text": "Second", "duration": 4.2},
        ]
    }
    p = tmp_path / "script.json"
    p.write_text(json.dumps(script), encoding="utf-8")
    out = tmp_path / "scenes_out"
    out.mkdir()
    sg = SceneGenerator(pexels_key=None, pixabay_key=None, output_dir=str(out), temp_dir=str(tmp_path / "tmp"))
    scenes = sg.generate_scenes_from_script(str(p))
    assert len(scenes) == 2
    assert scenes[0].scene_number == 1
    assert scenes[0].narration == "First line"
    assert scenes[0].duration == 3
    assert scenes[1].scene_number == 2
    assert scenes[1].duration == 4.2


def test_get_statistics_empty_and_mixed(tmp_path: Path):
    sg = SceneGenerator(pexels_key=None, pixabay_key=None, output_dir=str(tmp_path / "out"))
    assert sg.get_statistics([])["total_scenes"] == 0

    a = Scene(1, "a", 2)
    a.video_source = "stock"
    b = Scene(2, "b", 3)
    b.video_source = "ai"
    st = sg.get_statistics([a, b])
    assert st["total_scenes"] == 2
    assert st["total_duration"] == 5
    assert st["stock_video_scenes"] == 1
    assert st["ai_generated_scenes"] == 1
    assert st["stock_video_percentage"] == 50.0


def test_save_production_guide_writes_json(tmp_path: Path):
    out = tmp_path / "scenes"
    out.mkdir()
    sg = SceneGenerator(pexels_key=None, pixabay_key=None, output_dir=str(out))
    s = Scene(1, "n", 1.0)
    s.video_source = "stock"
    path = tmp_path / "guide.json"
    sg.save_production_guide([s], str(path))
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["total_scenes"] == 1
    assert len(data["scenes"]) == 1
    assert data["scenes"][0]["narration"] == "n"
