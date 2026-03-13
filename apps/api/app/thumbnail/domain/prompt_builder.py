"""Constrói o prompt de imagem para geração de thumbnail (estilo viral, sem texto na imagem)."""

_NO_TEXT_RULE = "The image must contain ZERO text: no words, no letters, no labels."


def build_prompt(visual_hook: str) -> str:
    """
    Gera o prompt de imagem para a IA a partir do visual hook.
    Padrão viral: central visual + profundidade + fundo cinematográfico.
    """
    central = (visual_hook or "").strip() or "Central visual based on the video topic."
    return (
        "Cinematic YouTube thumbnail, high contrast, vibrant colors.\n"
        f"Central Visual: {central}.\n"
        "Depth of field, dramatic rim lighting, glowing highlights.\n"
        "Background: dark cinematic environment with bokeh particles.\n"
        "High contrast, viral YouTube thumbnail style.\n"
        f"{_NO_TEXT_RULE}\n"
        "8k resolution."
    ).strip()
