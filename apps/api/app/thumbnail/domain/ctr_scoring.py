"""Pontuação heurística de CTR para thumbnails (visual hook + overlay)."""


def score_thumbnail(visual: str, overlay: str) -> float:
    """
    Calcula uma pontuação simples de potencial de CTR (0–10) com base em palavras-chave
    que tendem a performar bem em thumbnails virais.
    """
    score = 0.0
    v = (visual or "").lower()
    o = (overlay or "").lower()

    # Visual: ação dramática
    if "breaking" in v or "break" in v:
        score += 2.5
    if "exploding" in v or "explosion" in v or "burst" in v:
        score += 2.5
    if "shooting" in v or "launching" in v:
        score += 1.5
    if "transforming" in v or "turning into" in v:
        score += 1.5
    if "revealing" in v or "reveal" in v:
        score += 1.5
    if "shocked" in v or "shock" in v:
        score += 2.0
    if "glowing" in v or "dramatic" in v:
        score += 1.0
    if "cracked" in v or "snapping" in v or "tearing" in v:
        score += 1.5

    # Overlay: frases de curiosidade/urgência
    if "secret" in o:
        score += 2.0
    if "nobody" in o:
        score += 2.0
    if "hidden" in o or "truth" in o:
        score += 1.5
    if "changes everything" in o or "this is why" in o:
        score += 1.5
    if "exposed" in o or "lie" in o or "trap" in o:
        score += 1.5
    if "before it's too late" in o or "do this now" in o:
        score += 1.0
    if "stop" in o or "wrong" in o:
        score += 1.0

    return min(round(score, 1), 10.0)
