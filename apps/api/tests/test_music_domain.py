"""
Testes unitários do domain Music: StyleConfig e prompt_builder.
Lógica pura: prompt contém tags de fidelidade, energy/nostalgia e instrumental.
"""
import pytest

from app.music.domain.style_config import StyleConfig
from app.music.domain.prompt_builder import build_suno_prompt, get_remix_preset_tags
from app.music.domain.description_viral import generate_viral_description, generate_seo_txt


class TestStyleConfig:
    def test_valid_config(self):
        config = StyleConfig(genre_base="Lofi Hip Hop", energy=50, nostalgia=30)
        assert config.genre_base == "Lofi Hip Hop"
        assert config.energy == 50
        assert config.nostalgia == 30
        assert config.instrumental is True

    def test_energy_out_of_range_raises(self):
        with pytest.raises(ValueError, match="energy must be 0-100"):
            StyleConfig(genre_base="Jazz", energy=101)
        with pytest.raises(ValueError, match="energy must be 0-100"):
            StyleConfig(genre_base="Jazz", energy=-1)

    def test_nostalgia_out_of_range_raises(self):
        with pytest.raises(ValueError, match="nostalgia must be 0-100"):
            StyleConfig(genre_base="Jazz", nostalgia=101)


class TestPromptBuilder:
    def test_prompt_includes_fidelity_tags_always(self):
        config = StyleConfig(genre_base="Jazz", energy=50, nostalgia=30)
        prompt = build_suno_prompt(config)
        assert "44.1kHz" in prompt
        assert "high-fidelity" in prompt
        assert "professional studio mix" in prompt
        assert "wide stereo image" in prompt

    def test_prompt_includes_high_energy_tags_when_energy_above_80(self):
        config = StyleConfig(genre_base="House", energy=85, nostalgia=20)
        prompt = build_suno_prompt(config)
        assert "sidechained compression" in prompt or "driving bassline" in prompt
        assert "high-energy" in prompt or "mastered for clubs" in prompt

    def test_prompt_includes_nostalgia_tags_when_nostalgia_above_70(self):
        config = StyleConfig(genre_base="Synthwave", energy=40, nostalgia=75)
        prompt = build_suno_prompt(config)
        assert "vintage" in prompt or "1980s" in prompt or "tape hiss" in prompt
        assert "melancholic" in prompt or "analog" in prompt

    def test_prompt_includes_no_vocals_when_instrumental(self):
        config = StyleConfig(genre_base="Lofi", energy=50, nostalgia=30, instrumental=True)
        prompt = build_suno_prompt(config)
        assert "no vocals" in prompt
        assert "instrumental" in prompt

    def test_prompt_lofi_includes_spatial_tags(self):
        config = StyleConfig(genre_base="Lofi Hip Hop", energy=50, nostalgia=30)
        prompt = build_suno_prompt(config)
        assert "vinyl" in prompt or "tape" in prompt or "stereo" in prompt

    def test_prompt_genre_fusion_appears(self):
        config = StyleConfig(
            genre_base="Bossa Nova",
            genre_fusion="Trap",
            energy=50,
            nostalgia=30,
        )
        prompt = build_suno_prompt(config)
        assert "Bossa Nova" in prompt
        assert "Trap" in prompt
        assert "fused" in prompt

    def test_prompt_era_1980s(self):
        config = StyleConfig(genre_base="Synth", era="1980s Neon Synth", energy=50, nostalgia=50)
        prompt = build_suno_prompt(config)
        assert "1980s" in prompt or "synth" in prompt.lower()

    def test_prompt_no_duplicate_tokens(self):
        config = StyleConfig(genre_base="Lofi", energy=85, nostalgia=75)
        prompt = build_suno_prompt(config)
        parts = [p.strip().lower() for p in prompt.split(",")]
        assert len(parts) == len(set(parts))

    def test_prompt_fallback_unknown_genre_uses_high_quality_tags(self):
        config = StyleConfig(genre_base="UnknownNicheXYZ", energy=50, nostalgia=30)
        prompt = build_suno_prompt(config)
        assert "crystal clear mix" in prompt
        assert "balanced frequencies" in prompt
        assert "wide stereo imaging" in prompt

    def test_prompt_phonk_includes_phonk_tags(self):
        config = StyleConfig(genre_base="Phonk", energy=70, nostalgia=20)
        prompt = build_suno_prompt(config)
        assert "phonk" in prompt.lower() or "cowbell" in prompt.lower() or "distorted bass" in prompt

    def test_prompt_trap_includes_trap_tags(self):
        config = StyleConfig(genre_base="Trap", energy=60, nostalgia=10)
        prompt = build_suno_prompt(config)
        assert "sub-bass" in prompt or "hi-hats" in prompt or "punchy kick" in prompt

    def test_prompt_remix_preset_uses_preset_tags(self):
        config = StyleConfig(genre_base="", remix_preset="cyberpunk_drift", instrumental=True)
        prompt = build_suno_prompt(config)
        assert "phonk" in prompt.lower() or "synthwave" in prompt.lower()
        assert "no vocals" in prompt
        assert "44.1kHz" in prompt or "high-fidelity" in prompt

    def test_get_remix_preset_tags(self):
        tags = get_remix_preset_tags("mandelao_808")
        assert "808" in " ".join(tags).lower() or "funk" in " ".join(tags).lower()
        assert get_remix_preset_tags("") == []
        assert get_remix_preset_tags("invalid_preset") == []

    def test_prompt_no_double_commas(self):
        config = StyleConfig(genre_base="EDM", energy=90, nostalgia=80)
        prompt = build_suno_prompt(config)
        assert ", ," not in prompt


class TestDescriptionViral:
    def test_generate_viral_description_includes_tracklist_and_timestamps(self):
        tracks = [
            {"title": "Track One", "duration": 120},
            {"title": "Track Two", "duration": 195.5},
        ]
        out = generate_viral_description(tracks, album_title="My Album", style_name="Lofi")
        assert "My Album" in out
        assert "Lofi" in out
        assert "TRACKLIST" in out
        assert "0:00" in out
        assert "Track One" in out
        assert "Track Two" in out
        assert "2:00" in out or "5:15" in out  # segundo timestamp
        assert "44.1kHz" in out
        assert "INSCREVA-SE" in out or "INSCREVA" in out

    def test_generate_seo_txt_includes_title_and_tags(self):
        out = generate_seo_txt("Deep Focus", "Lofi")
        assert "Deep Focus" in out
        assert "Lofi" in out
        assert "TAGS" in out or "tags" in out.lower()
