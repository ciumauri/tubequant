"""Use case: geração de variações de prompts de thumbnail."""

from app.thumbnail.domain.variation_generator import generate_thumbnail_variations


class GenerateThumbnailVariationsUseCase:
    """Gera múltiplas variações de thumbnail (visual hook + image prompt + text overlay)."""

    def execute(self, video_title: str, variations: int = 5, niche: str | None = None) -> list[dict]:
        """
        Executa a geração de variações.
        :param video_title: Título do vídeo
        :param variations: Número de variações (1–20)
        :param niche: Nicho do canal (opcional, para futuro uso)
        :return: Lista de dicts com video_title, visual_hook, image_prompt, text_overlay
        """
        return generate_thumbnail_variations(video_title, count=variations, niche=niche)
