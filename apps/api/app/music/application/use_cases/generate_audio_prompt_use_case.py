"""
Use case: gera o prompt técnico para Suno v4 a partir da configuração de estilo.
Usa apenas o domain (prompt_builder); sem chamada LLM nem Suno.
"""
from typing import Any

from app.music.domain import StyleConfig, build_suno_prompt


class GenerateAudioPromptUseCase:
    """Gera prompt técnico para a API Suno v4 (camadas de mixagem, energia, nostalgia)."""

    def execute(self, style_config: StyleConfig) -> dict[str, Any]:
        """
        Retorna o prompt técnico pronto para enviar ao Suno.
        """
        prompt = build_suno_prompt(style_config)
        return {"prompt": prompt, "instrumental": style_config.instrumental}
