"""
Arquétipos de thumbnails virais — genéricos para qualquer nicho.
Thumbnail Viral Engine: tipo → visuals (múltiplos temas), overlay bank, emoção e score.
"""

import random
import re

# Arquétipos com hooks em vários temas (dinheiro, tech, saúde, sucesso, mistério, genérico)
THUMBNAIL_ARCHETYPES = {
    "explosion": [
        # Dinheiro / negócios
        "a vault exploding with gold coins, dramatic motion, fragments in air",
        "a piggy bank shattering into pieces, dramatic motion",
        "a credit card breaking into two pieces mid-air, fragments separating",
        "a safe door bursting open with light",
        # Tech / digital
        "a screen cracking under pressure, dramatic motion, fragments in air",
        "a firewall or barrier exploding into digital particles",
        "a lock or chain exploding open with light",
        # Genérico / impacto
        "a dam bursting open, dramatic release",
        "a box or container bursting open, dramatic motion",
        "something breaking through a barrier, dramatic motion",
    ],
    "transformation": [
        # Dinheiro / crescimento
        "a chain transforming into streams of money, dramatic motion",
        "a graph line shooting upward through the roof",
        "a rocket launching upward, dramatic motion",
        # Corpo / saúde / resultado
        "a dramatic before and after transformation moment",
        "a scale or progress bar filling up dramatically",
        "a caterpillar becoming a butterfly, symbolic transformation",
        # Tech / ideias
        "a light bulb transforming into a glowing idea or network",
        "data or code transforming into something valuable",
        # Genérico
        "a phoenix or symbol rising from ashes",
        "a door opening from darkness into light",
    ],
    "curiosity": [
        # Mistério / revelação
        "a hidden door revealing something valuable",
        "a mysterious glowing box or object in a dark room",
        "a secret compartment opening to reveal a surprise",
        "a key turning in a giant lock",
        "a curtain being pulled back to reveal a secret",
        # Genérico
        "a closed envelope or package about to be opened",
        "a person peering through a keyhole or door",
        "a treasure chest or container about to open",
        "a shadowy figure stepping into light",
    ],
    "power": [
        # Sucesso / liderança
        "a person standing on a podium or stage, victorious",
        "a champion holding a trophy or symbol of victory",
        "a speaker commanding attention in front of a crowd",
        "a hand reaching for or grasping a goal",
        # Dinheiro / negócios (opcional)
        "a businessman or leader standing over a decisive moment",
        "a crown or symbol of authority in dramatic lighting",
        # Genérico
        "a rocket launching upward, power and ambition",
        "a mountain peak or summit, achievement",
        "a person in a power pose, confident and strong",
    ],
    "shock": [
        # Reação / revelação
        "a person with a shocked or surprised expression, dramatic reaction",
        "a mask being torn off a face, revelation",
        "a dramatic reveal moment, before and after shock",
        "a candle burning at both ends, tension",
        # Genérico
        "a door blown open or burst open dramatically",
        "a screen or mirror cracking with a reflection",
        "something running out of control, chaos moment",
        "a person covering their mouth in shock",
    ],
}

# Overlays que geram CTR em qualquer nicho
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
    "DON'T IGNORE THIS",
    "THE TRUTH HURTS",
]

ARCHETYPE_EMOTION = {
    "explosion": "shock",
    "transformation": "discovery",
    "curiosity": "curiosity",
    "power": "authority",
    "shock": "shock",
}

ARCHETYPE_SCORE = {
    "explosion": 9,
    "transformation": 8,
    "curiosity": 8,
    "power": 7,
    "shock": 8,
}

# Nicho (normalizado) → palavras que aparecem nos hooks desse tema (para preferência)
_NICHE_TO_KEYWORDS: dict[str, list[str]] = {
    "financ": ["money", "cash", "coin", "vault", "bank", "gold", "credit", "business", "graph", "rocket"],
    "dinheiro": ["money", "cash", "coin", "vault", "gold", "business"],
    "tech": ["screen", "data", "code", "digital", "firewall", "light bulb", "network"],
    "tecnologia": ["screen", "data", "digital", "code"],
    "saúde": ["body", "transformation", "scale", "before", "after", "health"],
    "fitness": ["body", "transformation", "scale", "muscle"],
    "negócios": ["business", "podium", "trophy", "leader", "crowd"],
    "sucesso": ["podium", "trophy", "champion", "victory", "summit", "rocket"],
    "mistério": ["hidden", "secret", "curtain", "key", "reveal", "mysterious"],
    "relacionamentos": ["person", "face", "mask", "reveal", "reaction"],
    "produtividade": ["light bulb", "idea", "data", "graph", "transformation"],
}


def _normalize_niche(niche: str | None) -> str:
    if not niche or not str(niche).strip():
        return ""
    return str(niche).strip().lower()


def _hook_matches_niche(hook: str, keywords: list[str]) -> bool:
    h = hook.lower()
    return any(kw in h for kw in keywords)


def get_hooks_for_archetype(archetype: str, niche: str | None = None) -> list[str]:
    """
    Retorna hooks do arquétipo. Se niche for informado, prefere hooks que combinem
    com o tema (ex.: finanças → money, vault; tech → screen, data); senão retorna todos.
    """
    hooks = list(THUMBNAIL_ARCHETYPES.get(archetype, []))
    if not hooks:
        return []
    niche_norm = _normalize_niche(niche)
    if not niche_norm:
        return hooks
    # Encontrar keywords do nicho (pode ser substring: "Finanças" → "financ")
    keywords: list[str] = []
    for key, kws in _NICHE_TO_KEYWORDS.items():
        if key in niche_norm or niche_norm in key:
            keywords.extend(kws)
    keywords = list(dict.fromkeys(keywords))
    if not keywords:
        return hooks
    matching = [h for h in hooks if _hook_matches_niche(h, keywords)]
    return matching if matching else hooks


def emotion_label_for_display(emotion_key: str) -> str:
    if not emotion_key:
        return ""
    return emotion_key.capitalize()


def archetype_display_name(archetype_key: str) -> str:
    if not archetype_key:
        return ""
    return archetype_key.capitalize()


# Palavras do título → arquétipos sugeridos (qualquer nicho)
_TITLE_KEYWORDS_TO_ARCHETYPES: dict[str, list[str]] = {
    # Impacto / mudança
    "secret": ["curiosity", "shock"],
    "truth": ["curiosity", "shock"],
    "lie": ["shock", "curiosity"],
    "nobody": ["curiosity", "shock"],
    "change": ["transformation", "explosion"],
    "stop": ["shock", "power"],
    "watch": ["shock", "curiosity"],
    "exposed": ["shock", "curiosity"],
    "hidden": ["curiosity", "transformation"],
    "reveal": ["curiosity", "shock"],
    # Dinheiro / negócios
    "debt": ["transformation", "explosion"],
    "rich": ["power", "transformation"],
    "money": ["transformation", "explosion", "power"],
    "cash": ["explosion", "transformation", "power"],
    "vault": ["explosion", "curiosity"],
    "bank": ["explosion", "curiosity"],
    "invest": ["power", "transformation"],
    # Sucesso / poder
    "blueprint": ["curiosity", "power"],
    "win": ["power", "transformation"],
    "success": ["power", "transformation"],
    "mistake": ["shock", "curiosity"],
    "wrong": ["shock", "curiosity"],
    # Genérico
    "how": ["curiosity", "transformation"],
    "why": ["curiosity", "shock"],
    "best": ["power", "transformation"],
    "real": ["curiosity", "shock"],
    "big": ["shock", "power"],
}


def generate_visual_from_title(title: str, max_visuals: int = 5, niche: str | None = None) -> list[tuple[str, str]]:
    """
    Sugere (archetype, visual_hook) a partir do título (e opcionalmente nicho).
    Funciona para qualquer nicho: prefere hooks que combinem com o tema quando possível.
    """
    if not (title or "").strip():
        return []
    words = set(re.sub(r"[^\w\s]", " ", (title or "").lower()).split())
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
        hooks = get_hooks_for_archetype(ar, niche)
        if hooks:
            v = random.choice(hooks)
            if v not in seen:
                seen.add(v)
                chosen.append((ar, v))
    return chosen[:max_visuals]
