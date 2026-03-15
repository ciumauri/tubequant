"""Pontuação de CTR em 4 fatores: curiosity, motion, contrast, emotion."""

CURIOSITY_WORDS = [
    "hidden",
    "secret",
    "behind",
    "revealing",
    "unknown",
]

# Palavras de movimento (ação = mais cliques). Exploding/breaking têm peso maior.
MOTION_WORDS = [
    "breaking",
    "exploding",
    "transforming",
    "launching",
    "revealing",
    "apart",
    "bursting",
    "opening",
    "shooting",
    "turning",
    "activating",
]
MOTION_STRONG = {"exploding", "breaking", "bursting"}  # +3 cada; demais +2

CONTRAST_WORDS = [
    "glowing",
    "gold",
    "dark",
    "neon",
    "bright",
    "coins",  # often "gold coins" = contraste visual
]

EMOTION_VALUES = {
    "shock": 3,
    "curiosity": 3,
    "discovery": 3,
    "transformation": 2,
    "power": 2,
}


def calculate_ctr_score(visual: str, overlay: str, emotion: str | None = None) -> float:
    """
    Calcula potencial de CTR (0–10) com base em 4 fatores:
    curiosity (visual), motion (visual), contrast (visual), emotion (tipo).
    """
    v = (visual or "").lower()
    score = 0.0

    for word in CURIOSITY_WORDS:
        if word in v:
            score += 2

    for word in MOTION_WORDS:
        if word in v:
            score += 3 if word in MOTION_STRONG else 2

    for word in CONTRAST_WORDS:
        if word in v:
            score += 1

    emotion_key = (emotion or "").strip().lower()
    score += EMOTION_VALUES.get(emotion_key, 1)

    return min(round(score, 1), 10.0)


def score_thumbnail(visual: str, overlay: str, emotion: str | None = None) -> float:
    """Alias para calculate_ctr_score (compatibilidade)."""
    return calculate_ctr_score(visual, overlay, emotion)
