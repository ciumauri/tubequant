"""Testes do motor de cenas semânticas (frases + duração + anti-redundância)."""

from app.services.scene_engine import (
    _MARK_DESC,
    _MARK_PROMPT,
    build_redundancy_instruction_from_history,
    estimate_duration_seconds,
    format_mmss_range,
    generate_broll_prompts_batched,
    get_visual_category,
    merge_short_sentences,
    parse_broll_batch_response,
    parse_broll_llm_response,
    resolve_max_scenes,
    resolve_wpm,
)


def test_estimate_duration_bounds():
    d = estimate_duration_seconds("Hi.")
    assert 2.0 <= d <= 45.0
    long_s = "word " * 400
    d2 = estimate_duration_seconds(long_s)
    assert d2 <= 45.0


def test_format_mmss_range():
    assert "0:00" in format_mmss_range(0, 65)


def test_get_visual_category():
    assert get_visual_category("A marble statue of a philosopher in fog") == "CHAR"
    assert get_visual_category("Neon cityscape at night with rain") == "ENV"


def test_redundancy_instruction():
    p = ["statue of a man", "bust of a woman", "philosopher figure"]
    instr = build_redundancy_instruction_from_history(p)
    assert instr and "statue" in instr.lower() or "people" in instr.lower() or "MACRO" in instr


def test_merge_short_sentences():
    s = merge_short_sentences(["A.", "B short.", "This is a longer chunk that stands alone."])
    assert len(s) >= 1


def test_parse_broll_batch_response():
    raw = """```json
[
  {"prompt_en": "Wide shot of a desk with charts, 8k cinematic.", "desc_pt": "Mesa com gráficos."},
  {"prompt_en": "Macro coin spinning, dramatic light.", "desc_pt": "Moeda em close."}
]
```"""
    pairs = parse_broll_batch_response(raw, 2)
    assert len(pairs) == 2
    assert "desk" in pairs[0][0].lower()
    assert "Moeda" in pairs[1][1]


def test_generate_broll_prompts_batched_mock():
    def fake_fn(prompt: str) -> str:
        assert "VOICEOVER LINES" in prompt
        return """[{"prompt_en": "Test A photorealistic.", "desc_pt": "Cena A."}]"""

    pairs = generate_broll_prompts_batched(["One line only."], fake_fn, chunk_size=8, max_chunk_workers=2)
    assert len(pairs) == 1
    assert "Test A" in pairs[0][0]


def test_parse_broll_llm_response():
    raw = f"""{_MARK_PROMPT}
A person at a desk with papers, photorealistic.
{_MARK_DESC}
Plano médio: pessoa revisando contas na mesa."""
    pe, dpt = parse_broll_llm_response(raw)
    assert "desk" in pe.lower()
    assert "pessoa" in dpt.lower() or "mesa" in dpt.lower()


def test_resolve_max_scenes_and_wpm():
    assert 1 <= resolve_max_scenes(80) <= 400
    assert 80.0 <= resolve_wpm(100.0) <= 300.0


def test_calculate_sync_guide_from_aligned_scenes():
    from app.services.script_sync import calculate_sync_guide_from_aligned_scenes

    g = calculate_sync_guide_from_aligned_scenes(
        [
            {
                "audio_segment": "Hello world.",
                "scene_description_pt": "Olá em close.",
                "scene_prompt_en": "Test prompt",
                "timestamp_estimated": "0:00 - 0:05",
            }
        ]
    )
    assert len(g) == 1
    assert g[0]["duration_secs"] >= 4.0
    assert "Hello" in g[0]["narration"]
    assert "close" in g[0].get("scene_description", "").lower() or "Olá" in g[0].get("scene_description", "")
