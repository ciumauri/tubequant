"""Use case: geração de variações de prompts de thumbnail (Thumbnail Viral Engine)."""

from app.thumbnail.domain.variation_generator import generate_thumbnail_variations


class GenerateThumbnailVariationsUseCase:
    """Gera variações por arquétipos virais (explosion, transformation, curiosity, power, shock)."""

    def execute(self, video_title: str, variations: int = 5, niche: str | None = None) -> list[dict]:
        """
        Gera ideias de thumbnail com tipo, visual_hook, overlay, emotion, ctr_score, image_prompt.
        As primeiras 1–2 ideias podem ser baseadas no título (title → thumbnail).
        """
        return generate_thumbnail_variations(video_title, count=variations, niche=niche)
