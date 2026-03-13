"""
Arquétipos de thumbnails virais — padrões visuais que repetem em canais grandes.
Thumbnail Viral Engine: tipo → visuals, overlay bank, emoção e score por arquétipo.
"""
import random

# Arquétipos reais de thumbnails virais (padrões que performam bem)
THUMBNAIL_ARCHETYPES = {
    "explosion": [
        "a vault exploding with gold coins",
        "a piggy bank shattering into money",
        "a briefcase bursting open with cash",
        "a safe door bursting open with light",
        "a credit card snapping in half dramatically",
    ],
    "transformation": [
        "a chain transforming into streams of money",
        "a house turning into stacks of cash",
        "a laptop printing glowing dollar bills",
        "a thick chain breaking apart into money",
        "a rocket made of cash launching upward",
        "a graph line shooting upward through the roof",
    ],
    "curiosity": [
        "a hidden door revealing stacks of money",
        "a mysterious glowing safe in a dark room",
        "a secret compartment filled with gold",
        "a key turning in a giant lock",
        "a briefcase opening to reveal glowing cash",
        "a cracked piggy bank revealing gold coins",
    ],
    "power": [
        "a businessman standing over piles of money",
        "a glowing brain made of financial data",
        "a rocket made of cash launching upward",
        "a crown made of gold coins",
        "a hand catching falling gold coins",
        "a treasure chest overflowing with money",
    ],
    "shock": [
        "a person shocked by exploding coins",
        "a giant vault door blown open",
        "a money printer running out of control",
        "a businessman shocked by piles of money",
        "a mask being torn off a face",
        "a candle burning at both ends",
    ],
}

# Overlays que realmente geram CTR
OVERLAY_BANK = [
    "THE REAL SECRET",
    "NOBODY TELLS YOU",
    "THIS CHANGES EVERYTHING",
    "STOP DOING THIS",
    "THE BIG LIE",
    "THE BLUEPRINT",
    "WATCH THIS",
    "THE HIDDEN TRUTH",
    "THIS IS WHY",
    "EXPOSED",
]

# Emoção associada ao arquétipo (para exibição)
ARCHETYPE_EMOTION = {
    "explosion": "shock",
    "transformation": "discovery",
    "curiosity": "curiosity",
    "power": "authority",
    "shock": "shock",
}

# Score baseado em padrões virais (0–10)
ARCHETYPE_SCORE = {
    "explosion": 9,
    "transformation": 8,
    "curiosity": 8,
    "power": 7,
    "shock": 8,
}


def emotion_label_for_display(emotion_key: str) -> str:
    """Retorna rótulo para UI: discovery -> Discovery, authority -> Authority."""
    if not emotion_key:
        return ""
    return emotion_key.capitalize()


def archetype_display_name(archetype_key: str) -> str:
    """Retorna nome do tipo para UI: explosion -> Explosion."""
    if not archetype_key:
        return ""
    return archetype_key.capitalize()


# Palavras do título → arquétipos sugeridos (title → thumbnail)
_TITLE_KEYWORDS_TO_ARCHETYPES: dict[str, list[str]] = {
    "debt": ["transformation", "explosion"],
    "rich": ["power", "transformation"],
    "money": ["transformation", "explosion", "power"],
    "cash": ["explosion", "transformation", "power"],
    "secret": ["curiosity", "shock"],
    "vault": ["explosion", "curiosity"],
    "lie": ["shock", "curiosity"],
    "truth": ["curiosity", "shock"],
    "nobody": ["curiosity", "shock"],
    "change": ["transformation", "explosion"],
    "stop": ["shock", "power"],
    "watch": ["shock", "curiosity"],
    "blueprint": ["curiosity", "power"],
    "house": ["transformation", "power"],
    "chain": ["transformation", "explosion"],
    "bank": ["explosion", "curiosity"],
    "invest": ["power", "transformation"],
    "save": ["curiosity", "transformation"],
}


def generate_visual_from_title(title: str, max_visuals: int = 5) -> list[tuple[str, str]]:
    """
    Sugere (archetype, visual_hook) a partir do título do vídeo.
    Conecta title → thumbnail (keyword → arquétipos → hooks).
    Ex.: "How Rich People Use Debt" → (transformation, "a chain transforming into streams of money"), ...
    """
    if not (title or "").strip():
        return []
    words = set((title or "").lower().replace(",", " ").split())
    archetypes_to_use: list[str] = []
    for w in words:
        if w in _TITLE_KEYWORDS_TO_ARCHETYPES:
            for a in _TITLE_KEYWORDS_TO_ARCHETYPES[w]:
                if a not in archetypes_to_use:
                    archetypes_to_use.append(a)
    if not archetypes_to_use:
        archetypes_to_use = list(THUMBNAIL_ARCHETYPES.keys())
    chosen: list[tuple[str, str]] = []
    seen: set[str] = set()
    for ar in archetypes_to_use:
        if len(chosen) >= max_visuals:
            break
        hooks = THUMBNAIL_ARCHETYPES.get(ar, [])
        if hooks:
            v = random.choice(hooks)
            if v not in seen:
                seen.add(v)
                chosen.append((ar, v))
    return chosen[:max_visuals]
