"""
Gera variações de thumbnails por arquétipos virais.
Cada ideia: tipo (archetype) → visual, overlay, emotion, ctr_score, image_prompt.
Inclui 1–2 ideias baseadas no título (title → thumbnail) quando video_title é passado.
"""

import random

from app.thumbnail.domain.archetypes import (
    ARCHETYPE_EMOTION,
    ARCHETYPE_SCORE,
    OVERLAY_BANK,
    THUMBNAIL_ARCHETYPES,
    emotion_label_for_display,
    generate_visual_from_title,
    get_hooks_for_archetype,
)
from app.thumbnail.domain.prompt_builder import build_prompt


def _one_idea(
    video_title: str,
    archetype: str,
    visual: str,
    overlay: str,
) -> dict:
    emotion_key = ARCHETYPE_EMOTION.get(archetype, "curiosity")
    score = ARCHETYPE_SCORE.get(archetype, 7)
    return {
        "video_title": video_title,
        "visual_hook": visual,
        "image_prompt": build_prompt(visual),
        "text_overlay": overlay,
        "thumbnail_type": archetype,
        "emotion": emotion_label_for_display(emotion_key),
        "ctr_score": float(score),
    }


def generate_thumbnail_variations(video_title: str, count: int = 5, niche: str | None = None) -> list[dict]:
    """
    Gera `count` ideias de thumbnail usando arquétipos virais.
    As primeiras 1–2 ideias podem vir do título (generate_visual_from_title);
    o restante é aleatório por arquétipo.
    """
    overlays = list(OVERLAY_BANK)
    if count > len(overlays):
        overlays = overlays * (count // len(overlays) + 1)
    random.shuffle(overlays)

    results: list[dict] = []
    used_overlay_idx = 0

    # 1–2 ideias baseadas no título (e nicho quando houver)
    title_based = generate_visual_from_title(video_title or "", max_visuals=2, niche=niche)
    for archetype, visual in title_based:
        overlay = overlays[used_overlay_idx % len(overlays)]
        used_overlay_idx += 1
        results.append(_one_idea(video_title or "", archetype, visual, overlay))
        if len(results) >= count:
            return results

    # Restante: aleatório por arquétipo (hooks filtrados por nicho quando possível)
    archetypes = list(THUMBNAIL_ARCHETYPES.keys())
    for i in range(len(results), count):
        archetype = random.choice(archetypes)
        hooks = get_hooks_for_archetype(archetype, niche)
        visual = random.choice(hooks) if hooks else random.choice(THUMBNAIL_ARCHETYPES[archetype])
        overlay = overlays[used_overlay_idx % len(overlays)]
        used_overlay_idx += 1
        results.append(_one_idea(video_title or "", archetype, visual, overlay))

    return results
