# Music domain — value objects e lógica pura de prompt para Suno v4.
from app.music.domain.style_config import StyleConfig
from app.music.domain.prompt_builder import build_suno_prompt

__all__ = ["StyleConfig", "build_suno_prompt"]
