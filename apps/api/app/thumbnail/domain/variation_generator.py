"""Gera múltiplas variações de prompts de thumbnail (visual hook + overlay + image prompt + tipo + emotion + CTR)."""

import random

from app.thumbnail.domain.ctr_scoring import score_thumbnail
from app.thumbnail.domain.overlay_generator import OVERLAY_TEXTS
from app.thumbnail.domain.prompt_builder import build_prompt
from app.thumbnail.domain.visual_hooks import HOOKS_BY_TYPE, THUMBNAIL_TYPES


def _emotion_from_type(thumbnail_type: str) -> str:
    """Mapeia tipo para rótulo de emoção (ex.: shock -> Shock)."""
    return thumbnail_type.capitalize() if thumbnail_type else ""


def _build_pool_by_type(count: int) -> list[tuple[str, str]]:
    """Monta lista (visual_hook, thumbnail_type) garantindo variedade por tipo."""
    pool: list[tuple[str, str]] = []
    types_order = list(THUMBNAIL_TYPES)
    random.shuffle(types_order)
    idx_by_type = {t: 0 for t in THUMBNAIL_TYPES}
    for i in range(count):
        t = types_order[i % len(types_order)]
        hooks = HOOKS_BY_TYPE.get(t, [])
        if not hooks:
            continue
        pos = idx_by_type[t] % len(hooks)
        idx_by_type[t] += 1
        pool.append((hooks[pos], t))
    random.shuffle(pool)
    return pool[:count]


def generate_thumbnail_variations(video_title: str, count: int = 5, niche: str | None = None) -> list[dict]:
    """
    Gera `count` variações de thumbnail com tipo (shock/curiosity/transformation/discovery),
    emotion, image_prompt e ctr_score. Nicho reservado para futura filtragem.
    """
    hook_type_pool = _build_pool_by_type(count)
    if count > len(OVERLAY_TEXTS):
        overlays_pool = OVERLAY_TEXTS * (count // len(OVERLAY_TEXTS) + 1)
    else:
        overlays_pool = list(OVERLAY_TEXTS)
    random.shuffle(overlays_pool)

    results = []
    for i in range(count):
        visual, thumbnail_type = hook_type_pool[i % len(hook_type_pool)]
        overlay = overlays_pool[i % len(overlays_pool)]
        prompt = build_prompt(visual)
        ctr = score_thumbnail(visual, overlay)
        emotion = _emotion_from_type(thumbnail_type)
        results.append({
            "video_title": video_title,
            "visual_hook": visual,
            "image_prompt": prompt,
            "text_overlay": overlay,
            "thumbnail_type": thumbnail_type,
            "emotion": emotion,
            "ctr_score": ctr,
        })
    return results
