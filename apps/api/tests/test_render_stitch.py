"""Testes do stitch (schemas + política de integridade)."""

import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from app.schemas.render import (
    BackgroundMusic,
    RenderRecipe,
    RenderSegment,
    SubtitleCue,
    effective_segments_for_stitch,
    recipe_from_request_payload,
)
from app.video.application.services.ffmpeg_recipe_builder import (
    FFmpegRecipeBuilder,
    freeze_pad_seconds,
)
from app.video.application.services.subtitle_generator import (
    format_srt_timestamp,
    normalize_cues_for_beat,
    write_atomic_beat_srt,
    write_beat_srts_for_segments,
    write_dynamic_beat_srt,
)
from app.video.application.services.render_asset_fetcher import stage_segments_for_render
from app.video.domain.styles import resolve_stitch_subtitle_force_style


def test_effective_segments_rejects_failed_when_no_partial():
    recipe = RenderRecipe(
        job_id="j1",
        segments=[RenderSegment(0, "a0.mp3", "v0.mp4", 3.0)],
        allow_partial_render=False,
    )
    with pytest.raises(ValueError, match="allow_partial_render"):
        effective_segments_for_stitch(recipe, [0])


def test_effective_segments_filters_when_partial_allowed():
    recipe = RenderRecipe(
        job_id="j1",
        segments=[
            RenderSegment(0, "a0.mp3", "v0.mp4", 3.0),
            RenderSegment(1, "a1.mp3", "v1.mp4", 2.0),
        ],
        allow_partial_render=True,
    )
    out = effective_segments_for_stitch(recipe, [1])
    assert [s.index for s in out] == [0]


def test_ffmpeg_builder_validate_empty_raises():
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(job_id="x", segments=[])
    with pytest.raises(ValueError, match="Nenhum segmento"):
        builder.validate_recipe(recipe, [])


def test_build_ffmpeg_argv_two_segments_structure():
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(job_id="j1", segments=[], resolution="1080x1920")
    segs = [
        RenderSegment(0, "/tmp/a0.mp3", "/tmp/v0.mp4", 2.5, "video"),
        RenderSegment(1, "/tmp/a1.mp3", "/tmp/v1.mp4", 3.0, "video"),
    ]
    argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4")
    assert argv[0] == "ffmpeg" or argv[0].endswith("ffmpeg")
    assert "-filter_complex" in argv
    fc = argv[argv.index("-filter_complex") + 1]
    assert "concat=n=2:v=1:a=1[v_out][a_out]" in fc
    assert "[v0][a0][v1][a1]" in fc
    assert "atrim=start=" in fc and ":end=" in fc
    assert argv[-1] == "/tmp/out.mp4"
    # inputs: 4 ficheiros alternados (-i a0 -i v0 -i a1 -i v1)
    assert argv.count("-i") == 4


def test_build_ffmpeg_argv_audio_start_sec_fatia_narracao():
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(job_id="j1", segments=[], resolution="640x480")
    segs = [
        RenderSegment(0, "/tmp/a.mp3", "/tmp/v.mp4", 3.0, "video", audio_start_sec=2.5),
    ]
    with patch(
        "app.video.application.services.ffmpeg_recipe_builder.ffprobe_media_duration_sec",
        return_value=10.0,
    ):
        argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4")
    fc = argv[argv.index("-filter_complex") + 1]
    assert "atrim=start=2.5:end=5.5" in fc or "atrim=start=2.5:end=5.499" in fc


def test_recipe_payload_parses_audio_start_sec():
    r = recipe_from_request_payload(
        "jid",
        {
            "segments": [
                {
                    "index": 0,
                    "audio_path": "n.mp3",
                    "visual_path": "v.mp4",
                    "duration_sec": 2,
                    "audio_start_sec": 12.25,
                }
            ]
        },
    )
    assert abs(r.segments[0].audio_start_sec - 12.25) < 1e-9


def test_stage_segments_reuses_single_local_audio(tmp_path):
    shared = tmp_path / "narr.mp3"
    shared.write_bytes(b"x" * 200)
    v1 = tmp_path / "v1.jpg"
    v2 = tmp_path / "v2.jpg"
    v1.write_bytes(b"jpeg")
    v2.write_bytes(b"jpeg")
    wd = tempfile.mkdtemp()
    try:
        segs = [
            RenderSegment(0, str(shared), str(v1), 1.0, "image", audio_start_sec=0.0),
            RenderSegment(1, str(shared), str(v2), 1.0, "image", audio_start_sec=4.0),
        ]
        out = stage_segments_for_render(segs, wd, user_id="00000000-0000-0000-0000-000000000001")
        assert out[0].audio_path == out[1].audio_path
        assert Path(out[0].audio_path).is_file()
        assert out[0].audio_start_sec == 0.0
        assert out[1].audio_start_sec == 4.0
    finally:
        import shutil

        shutil.rmtree(wd, ignore_errors=True)


def test_freeze_pad_seconds():
    assert freeze_pad_seconds(5.2, None) == 5.2
    assert freeze_pad_seconds(5.2, 10.0) == 0.0
    assert abs(freeze_pad_seconds(5.2, 3.0) - 2.2) < 1e-9


def test_build_ffmpeg_argv_video_full_tpad_when_ffprobe_none():
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(job_id="j1", segments=[], resolution="640x480")
    segs = [
        RenderSegment(0, "/tmp/a.mp3", "/tmp/v0.mp4", 4.5, "video"),
    ]
    with patch(
        "app.video.application.services.ffmpeg_recipe_builder.ffprobe_media_duration_sec",
        return_value=None,
    ):
        argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4")
    fc = argv[argv.index("-filter_complex") + 1]
    assert "tpad=stop_mode=clone" in fc
    assert "stop_duration=4.5" in fc or "stop_duration=4.499" in fc


def test_build_ffmpeg_argv_video_adds_tpad_when_stock_short():
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(job_id="j1", segments=[], resolution="640x480")
    segs = [
        RenderSegment(0, "/tmp/a.mp3", "/tmp/v0.mp4", 5.2, "video"),
    ]
    with patch(
        "app.video.application.services.ffmpeg_recipe_builder.ffprobe_media_duration_sec",
        return_value=3.0,
    ):
        argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4")
    fc = argv[argv.index("-filter_complex") + 1]
    assert "tpad=stop_mode=clone" in fc
    assert "stop_duration=2.2" in fc or "stop_duration=2.199" in fc


def test_format_srt_timestamp_zero():
    assert format_srt_timestamp(0) == "00:00:00,000"
    assert format_srt_timestamp(61.5) == "00:01:01,500"


def test_write_atomic_beat_srt_roundtrip():
    d = Path(tempfile.mkdtemp()) / "t.srt"
    write_atomic_beat_srt(d, "Olá\nmundo", 3.25)
    body = d.read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:03,250" in body
    assert "Olá" in body and "mundo" in body


def test_resolve_stitch_subtitle_force_style_presets():
    sub = resolve_stitch_subtitle_force_style("subtitle")
    assert "Alignment=2" in sub and "MarginV=72" in sub
    viral = resolve_stitch_subtitle_force_style("viral")
    assert "Alignment=5" in viral and "PrimaryColour=&H0000FFFF&" in viral
    impact = resolve_stitch_subtitle_force_style("impact")
    assert "Shadow=2" in impact
    assert resolve_stitch_subtitle_force_style("unknown-style") == sub
    assert resolve_stitch_subtitle_force_style(None) == sub


def test_build_ffmpeg_argv_burn_in_subtitles_chain():
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(job_id="j1", segments=[], resolution="640x480")
    segs = [
        RenderSegment(0, "/tmp/a.mp3", "/tmp/v.mp4", 2.0, "video", subtitle_text="Oi"),
    ]
    wd = Path(tempfile.mkdtemp())
    sp_file = wd / "beat_000.srt"
    sp_file.write_text("1\n00:00:00,000 --> 00:00:02,000\nOi\n", encoding="utf-8")
    with patch(
        "app.video.application.services.ffmpeg_recipe_builder.ffprobe_media_duration_sec",
        return_value=10.0,
    ):
        argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4", subtitle_paths=[str(sp_file)])
    fc = argv[argv.index("-filter_complex") + 1]
    assert "[prep0]" in fc
    assert "subtitles=" in fc
    assert "beat_000.srt" in fc


def test_build_ffmpeg_argv_burn_in_subtitles_viral_style():
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(
        job_id="j1",
        segments=[],
        resolution="640x480",
        subtitle_style="viral",
    )
    segs = [
        RenderSegment(0, "/tmp/a.mp3", "/tmp/v.mp4", 2.0, "video", subtitle_text="Oi"),
    ]
    wd = Path(tempfile.mkdtemp())
    sp_file = wd / "beat_000.srt"
    sp_file.write_text("1\n00:00:00,000 --> 00:00:02,000\nOi\n", encoding="utf-8")
    with patch(
        "app.video.application.services.ffmpeg_recipe_builder.ffprobe_media_duration_sec",
        return_value=10.0,
    ):
        argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4", subtitle_paths=[str(sp_file)])
    fc = argv[argv.index("-filter_complex") + 1]
    assert "Alignment=5" in fc
    assert "PrimaryColour=&H0000FFFF&" in fc


def test_normalize_cues_clamps_to_beat_duration():
    cues = [
        SubtitleCue("a", 0.0, 0.5),
        SubtitleCue("b", 0.5, 999.0),
    ]
    n = normalize_cues_for_beat(cues, beat_duration_sec=2.0)
    assert len(n) == 2
    assert n[1][2] == 2.0


def test_write_dynamic_beat_srt_two_cues():
    d = Path(tempfile.mkdtemp()) / "dyn.srt"
    write_dynamic_beat_srt(
        d,
        [
            SubtitleCue("Olá", 0.0, 0.4),
            SubtitleCue("mundo", 0.4, 1.2),
        ],
        beat_duration_sec=5.0,
    )
    txt = d.read_text(encoding="utf-8")
    assert txt.count("-->") == 2
    assert "Olá" in txt and "mundo" in txt


def test_recipe_payload_parses_cues():
    recipe = recipe_from_request_payload(
        "jid",
        {
            "segments": [
                {
                    "index": 0,
                    "audio_path": "a.mp3",
                    "visual_path": "v.mp4",
                    "duration_sec": 3,
                    "cues": [{"text": "Oi", "start": 0, "end": 1}],
                }
            ]
        },
    )
    assert recipe.segments[0].subtitle_cues is not None
    assert recipe.segments[0].subtitle_cues[0].word == "Oi"


def test_recipe_payload_parses_subtitle_style():
    r = recipe_from_request_payload(
        "jid",
        {
            "subtitle_style": "VIRAL",
            "segments": [
                {
                    "index": 0,
                    "audio_path": "a.mp3",
                    "visual_path": "v.mp4",
                    "duration_sec": 3,
                }
            ],
        },
    )
    assert r.subtitle_style == "viral"


def test_recipe_payload_parses_background_music():
    r = recipe_from_request_payload(
        "jid",
        {
            "segments": [
                {
                    "index": 0,
                    "audio_path": "a.mp3",
                    "visual_path": "v.mp4",
                    "duration_sec": 2,
                }
            ],
            "background_music": {
                "source": "https://example.com/bgm.mp3",
                "volume": 0.4,
                "ducking": False,
            },
        },
    )
    assert r.background_music is not None
    assert r.background_music.source == "https://example.com/bgm.mp3"
    assert abs(r.background_music.volume - 0.4) < 1e-9
    assert r.background_music.ducking is False


def test_build_ffmpeg_argv_two_segments_with_bgm_ducking(tmp_path):
    bgm = tmp_path / "bed.mp3"
    bgm.write_bytes(b"\x00" * 64)
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(
        job_id="j1",
        segments=[],
        resolution="1080x1920",
        background_music=BackgroundMusic(source="x", volume=0.3, ducking=True),
    )
    segs = [
        RenderSegment(0, "/tmp/a0.mp3", "/tmp/v0.mp4", 2.5, "video"),
        RenderSegment(1, "/tmp/a1.mp3", "/tmp/v1.mp4", 3.0, "video"),
    ]
    argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4", bgm_path=str(bgm))
    assert argv.count("-i") == 5
    si = argv.index("-stream_loop")
    assert argv[si + 1] == "-1"
    assert argv[si + 2] == "-i" and argv[si + 3] == str(bgm)
    fc = argv[argv.index("-filter_complex") + 1]
    assert "concat=n=2:v=1:a=0[v_out]" in fc
    assert "concat=n=2:v=0:a=1[voice_raw]" in fc
    assert "[4:a]" in fc
    assert "sidechaincompress=threshold=0.1:ratio=20:attack=20:release=200" in fc
    assert "amix=inputs=2:duration=first:dropout_transition=0" in fc
    assert "volume=0.3" in fc


def test_build_ffmpeg_argv_bgm_without_ducking(tmp_path):
    bgm = tmp_path / "bed.mp3"
    bgm.write_bytes(b"\x00" * 64)
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(
        job_id="j1",
        segments=[],
        resolution="1080x1920",
        background_music=BackgroundMusic(source="x", volume=0.5, ducking=False),
    )
    segs = [RenderSegment(0, "/tmp/a.mp3", "/tmp/v.mp4", 2.0, "video")]
    argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4", bgm_path=str(bgm))
    fc = argv[argv.index("-filter_complex") + 1]
    assert "sidechaincompress" not in fc
    assert "[voice_raw][bgm_trim]amix=inputs=2:duration=first:dropout_transition=0" in fc


def test_write_beat_srts_for_segments_respects_burn_flag():
    segs = [
        RenderSegment(0, "a", "v", 1.0, "video", subtitle_text="x"),
    ]
    wd = tempfile.mkdtemp()
    paths = write_beat_srts_for_segments(segs, wd, burn_subtitles=False)
    assert paths == [None]
    paths2 = write_beat_srts_for_segments(segs, wd, burn_subtitles=True)
    assert paths2[0] is not None
    assert Path(paths2[0]).is_file()


def test_build_ffmpeg_argv_image_uses_loop():
    builder = FFmpegRecipeBuilder()
    recipe = RenderRecipe(job_id="j1", segments=[], resolution="720x1280")
    segs = [
        RenderSegment(0, "/tmp/a.mp3", "/tmp/x.jpg", 4.0, "image"),
    ]
    argv = builder.build_ffmpeg_argv(recipe, segs, "/tmp/out.mp4")
    fc = argv[argv.index("-filter_complex") + 1]
    assert "loop=loop=-1:size=1:start=0" in fc


def test_enqueue_integrity_raises_without_partial():
    from unittest.mock import MagicMock

    from app.video.application.use_cases.render_stitch_service import enqueue_render_stitch_from_api

    db = MagicMock()
    uid = str(uuid.uuid4())
    body = {
        "segments": [
            {
                "index": 0,
                "audio_path": "x.mp3",
                "visual_path": "y.mp4",
                "duration_sec": 2.5,
                "asset_type": "video",
            }
        ],
        "failed_indices": [0],
        "allow_partial_render": False,
    }
    with pytest.raises(ValueError, match="failed_indices"):
        enqueue_render_stitch_from_api(db, user_id=uid, body=body)
