# Music domain — value objects e lógica pura de prompt para Suno v4.
from app.music.domain.style_config import StyleConfig
from app.music.domain.prompt_builder import build_suno_prompt, get_remix_preset_tags

from app.music.domain.description_viral import generate_viral_description, generate_seo_txt

__all__ = [
    "StyleConfig",
    "build_suno_prompt",
    "get_remix_preset_tags",
    "generate_viral_description",
    "generate_seo_txt",
]
