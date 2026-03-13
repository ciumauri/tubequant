"""Gera múltiplas variações de prompts de thumbnail (visual hook + overlay + image prompt)."""

import random

from app.thumbnail.domain.overlay_generator import OVERLAY_TEXTS
from app.thumbnail.domain.prompt_builder import build_prompt
from app.thumbnail.domain.visual_hooks import VISUAL_HOOKS


def generate_thumbnail_variations(video_title: str, count: int = 5, niche: str | None = None) -> list[dict]:
    """
    Gera `count` variações de thumbnail (visual_hook, image_prompt, text_overlay).
    `niche` reservado para futura filtragem/contexto por nicho.
    """
    if count > len(VISUAL_HOOKS):
        hooks_pool = VISUAL_HOOKS * (count // len(VISUAL_HOOKS) + 1)
    else:
        hooks_pool = list(VISUAL_HOOKS)
    if count > len(OVERLAY_TEXTS):
        overlays_pool = OVERLAY_TEXTS * (count // len(OVERLAY_TEXTS) + 1)
    else:
        overlays_pool = list(OVERLAY_TEXTS)

    random.shuffle(hooks_pool)
    random.shuffle(overlays_pool)

    results = []
    for i in range(count):
        visual = hooks_pool[i % len(hooks_pool)]
        overlay = overlays_pool[i % len(overlays_pool)]
        prompt = build_prompt(visual)
        results.append({
            "video_title": video_title,
            "visual_hook": visual,
            "image_prompt": prompt,
            "text_overlay": overlay,
        })
    return results
