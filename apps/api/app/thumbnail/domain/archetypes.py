"""
Arquétipos de thumbnails virais — genéricos para qualquer nicho.
Arquitetura: estrutura visual universal + objetos por nicho (parametrização).
Pipeline: niche → archetype → visual (structure + niche_objects) → overlay → score.
"""

import random
import re

# ---------------------------------------------------------------------------
# 1) Estruturas visuais universais (placeholders: {object}, {result})
# Funcionam para qualquer nicho ao injetar objetos do NICHE_OBJECTS.
# ---------------------------------------------------------------------------
VISUAL_STRUCTURES = {
    "explosion": [
        "{object} exploding dramatically, fragments in air",
        "{object} bursting open with energy",
        "{object} shattering into pieces, dramatic motion",
        "{object} breaking through a barrier, dramatic release",
        "a barrier or lock exploding to reveal {object}",
    ],
    "transformation": [
        "{object} transforming into {result}, dramatic motion",
        "{object} breaking apart into {result}",
        "{object} becoming {result}, dramatic change",
        "{object} rising or evolving into {result}",
    ],
    "curiosity": [
        "a hidden compartment revealing {object}",
        "a locked {object} about to open",
        "a secret door revealing {object}",
        "a mysterious glowing {object} in a dark room",
        "a curtain being pulled back to reveal {object}",
    ],
    "power": [
        "someone controlling or holding {object}, victorious",
        "a glowing powerful {object} in dramatic lighting",
        "a massive pile of {object}, achievement",
        "{object} as a symbol of authority or success",
        "a champion or leader with {object}",
    ],
    "shock": [
        "a person reacting to {object}, shocked expression",
        "{object} exposed or uncovered suddenly",
        "a mask or barrier torn off revealing {object}",
        "{object} in a chaos moment, dramatic reaction",
    ],
}

# ---------------------------------------------------------------------------
# 3) Filtro de palavras vagas — evita prompts que modelos de imagem não materializam
# ---------------------------------------------------------------------------
VAGUE_WORDS = [
    "something",  # palavra vaga em qualquer contexto
    "something valuable",
    "something powerful",
    "something dramatic",
    "something big",
    "something important",
    "before and after",
]

# Objetos concretos que indicam visual renderizável (pelo menos um deve aparecer)
CONCRETE_OBJECT_WORDS = [
    "door", "safe", "vault", "chain", "card", "coin", "coins", "brain", "laptop",
    "dumbbell", "book", "rocket", "key", "envelope", "box", "lock", "barrier",
    "piggy", "bank", "cash", "money", "trophy", "podium", "arm", "weight",
    "screen", "phone", "server", "desk", "notebook", "calendar", "crown",
    "chest", "compartment", "curtain", "mask", "hand", "person",
]


def is_visual_valid(visual: str) -> bool:
    """Rejeita visuals com palavras vagas (modelos de imagem não materializam)."""
    if not visual or not visual.strip():
        return False
    v = visual.lower()
    for phrase in VAGUE_WORDS:
        if phrase in v:
            return False
    return True


def has_concrete_object(visual: str) -> bool:
    """Exige pelo menos um objeto concreto no visual."""
    if not visual or not visual.strip():
        return False
    v = visual.lower()
    return any(obj in v for obj in CONCRETE_OBJECT_WORDS)


def validate_visual(visual: str) -> bool:
    """Valida: sem palavras vagas e com objeto concreto."""
    return is_visual_valid(visual) and has_concrete_object(visual)


def generate_visual_safe(niche: str | None, archetype: str, max_attempts: int = 10) -> str:
    """
    Gera um visual parametrizado válido (sem palavras vagas, com objeto concreto).
    Tenta até max_attempts vezes; se nenhum passar, retorna o último gerado.
    """
    last = ""
    for _ in range(max_attempts):
        last = generate_visual(niche, archetype)
        if validate_visual(last):
            return last
    return last

# ---------------------------------------------------------------------------
# 2) Objetos por nicho (object + result para preencher as estruturas)
# Chave normalizada (finance, tech, fitness, etc.) usada por generate_visual.
# ---------------------------------------------------------------------------
NICHE_OBJECTS: dict[str, dict[str, list[str]]] = {
    "finance": {
        "object": [
            "gold coins",
            "cash stacks",
            "a credit card",
            "a bank vault",
            "a pile of money",
            "a piggy bank",
            "a graph shooting upward",
        ],
        "result": [
            "streams of money",
            "gold coins",
            "flying cash",
            "wealth and growth",
            "financial freedom",
        ],
    },
    "fitness": {
        "object": [
            "a dumbbell",
            "a muscular arm",
            "a gym weight",
            "a fitness tracker",
            "a running shoe",
        ],
        "result": [
            "massive strength",
            "explosive energy",
            "a transformed body",
            "peak performance",
        ],
    },
    "tech": {
        "object": [
            "a glowing AI brain",
            "a laptop",
            "a neural network",
            "a server or data center",
            "a smartphone",
        ],
        "result": [
            "streams of data",
            "digital energy",
            "powerful software",
            "connected systems",
        ],
    },
    "productivity": {
        "object": [
            "a messy desk",
            "a notebook",
            "a calendar",
            "a to-do list",
            "a clock",
        ],
        "result": [
            "perfect organization",
            "a clean productivity system",
            "clarity and focus",
            "done tasks",
        ],
    },
    "business": {
        "object": [
            "a podium",
            "a trophy",
            "a handshake",
            "a contract",
            "a chart going up",
        ],
        "result": [
            "deal closed",
            "victory and growth",
            "partnership",
            "success",
        ],
    },
    "education": {
        "object": [
            "a book",
            "a light bulb",
            "a graduation cap",
            "a student",
            "a whiteboard",
        ],
        "result": [
            "understanding",
            "new skills",
            "breakthrough idea",
            "mastery",
        ],
    },
    "gaming": {
        "object": [
            "a game controller",
            "a character",
            "a screen",
            "a level or map",
            "a power-up",
        ],
        "result": [
            "victory screen",
            "unlocked achievement",
            "high score",
            "epic moment",
        ],
    },
    "self_improvement": {
        "object": [
            "a person breaking a chain",
            "a mirror",
            "a habit loop",
            "a comfort zone",
            "a goal",
        ],
        "result": [
            "freedom",
            "clarity",
            "new identity",
            "breakthrough",
            "success",
        ],
    },
    "storytelling": {
        "object": [
            "a book",
            "a story",
            "a character",
            "a plot twist",
            "a cliffhanger",
        ],
        "result": [
            "revelation",
            "emotional payoff",
            "unexpected truth",
            "resolution",
        ],
    },
    "generic": {
        "object": [
            "a vault",
            "a box or container",
            "a door",
            "a key",
            "a symbol of change",
            "something valuable",
            "a barrier",
        ],
        "result": [
            "revelation",
            "success",
            "transformation",
            "breakthrough",
            "power",
        ],
    },
}

# Mapeamento: nicho (string do usuário) → chave NICHE_OBJECTS
_NICHE_TO_KEY: dict[str, str] = {
    "finance": "finance",
    "financ": "finance",
    "finanças": "finance",
    "dinheiro": "finance",
    "money": "finance",
    "invest": "finance",
    "tech": "tech",
    "tecnologia": "tech",
    "technology": "tech",
    "programação": "tech",
    "software": "tech",
    "fitness": "fitness",
    "academia": "fitness",
    "musculação": "fitness",
    "saúde": "fitness",
    "health": "fitness",
    "productivity": "productivity",
    "produtividade": "productivity",
    "business": "business",
    "negócios": "business",
    "empreendedorismo": "business",
    "education": "education",
    "educação": "education",
    "estudo": "education",
    "gaming": "gaming",
    "games": "gaming",
    "jogos": "gaming",
    "self improvement": "self_improvement",
    "autodesenvolvimento": "self_improvement",
    "storytelling": "storytelling",
    "história": "storytelling",
    "documentary": "storytelling",
    "documentário": "storytelling",
}


def _resolve_niche_key(niche: str | None) -> str:
    """Retorna a chave de NICHE_OBJECTS para o nicho informado, ou 'generic'."""
    if not niche or not str(niche).strip():
        return "generic"
    norm = str(niche).strip().lower()
    # Busca exata ou substring (ex.: "Finanças" → norm "finanças" → key "finance")
    for key, canonical in _NICHE_TO_KEY.items():
        if key in norm or norm in key:
            return canonical
    return "generic"


def generate_visual(niche: str | None, archetype: str) -> str:
    """
    Gera um visual parametrizado: estrutura universal + objetos do nicho.
    Funciona para qualquer nicho. Se o nicho não estiver mapeado, usa 'generic'.
    """
    structures = VISUAL_STRUCTURES.get(archetype)
    if not structures:
        # Fallback: primeiro arquétipo com estrutura genérica
        archetype = list(VISUAL_STRUCTURES.keys())[0] if VISUAL_STRUCTURES else "explosion"
        structures = VISUAL_STRUCTURES.get(archetype, ["{object} in a dramatic scene"])
    niche_key = _resolve_niche_key(niche)
    objects = NICHE_OBJECTS.get(niche_key, NICHE_OBJECTS["generic"])
    obj_list = objects.get("object", NICHE_OBJECTS["generic"]["object"])
    result_list = objects.get("result", NICHE_OBJECTS["generic"]["result"])
    structure = random.choice(structures)
    obj = random.choice(obj_list)
    result = random.choice(result_list)
    try:
        return structure.format(object=obj, result=result)
    except KeyError:
        return structure.replace("{object}", obj).replace("{result}", result)


# ---------------------------------------------------------------------------
# Legado: hooks fixos por arquétipo (fallback quando não usar parametrização)
# ---------------------------------------------------------------------------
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
    Retorna hooks do arquétipo. Se niche for informado, usa generate_visual_safe
    (visuals válidos: sem palavras vagas, com objeto concreto); senão retorna a lista legada.
    """
    if niche and str(niche).strip():
        seen: set[str] = set()
        out: list[str] = []
        for _ in range(16):
            if len(out) >= 8:
                break
            v = generate_visual_safe(niche, archetype)
            if v not in seen:
                seen.add(v)
                out.append(v)
        return out if out else [generate_visual_safe(niche, archetype)]
    hooks = list(THUMBNAIL_ARCHETYPES.get(archetype, []))
    return hooks if hooks else []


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
