"""
Constrói o prompt técnico para Suno v4 a partir de StyleConfig.
Lógica pura de domínio: camadas de fidelidade, espacialidade, instrumentação;
regras Energia > 80% e Nostalgia > 70%. Sem I/O.
"""
from app.music.domain.style_config import StyleConfig

# Tags sempre injetadas (fidelidade)
_FIDELITY_TAGS = [
    "high-fidelity",
    "44.1kHz",
    "professional studio mix",
    "wide stereo image",
    "studio-grade",
    "high dynamic range",
    "professionally mastered",
]

# Por gênero base (espacialidade / reverb) — chave lower para match
# Cobertura: relaxamento, Brasil, produtividade, games, academia, viral/trends
_SPATIAL_BY_GENRE: dict[str, list[str]] = {
    # Relaxamento / estudo
    "lofi": ["vintage tape saturation", "vinyl crackle", "wide stereo field", "warm lo-fi"],
    "lofi hip hop": ["vintage tape saturation", "vinyl crackle", "wide stereo field", "warm lo-fi"],
    "synthwave": ["80s reverb", "wide stereo field", "analog synth warmth"],
    "retro": ["vintage tape saturation", "wide stereo field"],
    "meditative": ["spacious reverb", "wide stereo field", "calm atmosphere"],
    "sleep": ["spacious reverb", "wide stereo field", "calm atmosphere"],
    "chill": ["vintage tape saturation", "wide stereo field", "warm lo-fi"],
    # Brasil
    "bossa nova": ["warm room reverb", "wide stereo field", "intimate"],
    "jazz": ["warm room reverb", "wide stereo field", "brushed snare", "upright bass"],
    "samba": ["authentic 7-string nylon guitar", "crisp pandeiro", "deep surdo patterns", "wide stereo field"],
    "sertanejo": ["warm room reverb", "wide stereo field", "acoustic guitar", "clean vocals space"],
    # Funk (Mandelão / Phoenix / Carioca) — tratamento técnico para peso e viralização
    "funk proibidão": ["lo-fi grit", "MPC drum machine style", "heavy bass", "raw underground atmosphere"],
    "funk vintage": ["lo-fi grit", "MPC drum machine style", "heavy bass", "raw underground atmosphere"],
    "proibidão": ["lo-fi grit", "MPC drum machine style", "heavy bass", "raw underground atmosphere"],
    "funk brasileiro": ["heavy sub-bass", "aggressive 808 drum kit", "vocal chops", "brazilian phonk elements", "high-energy funk beat"],
    "funk carioca": ["heavy sub-bass", "aggressive 808 drum kit", "vocal chops", "brazilian phonk elements", "high-energy funk beat"],
    "mandelão": ["heavy sub-bass", "aggressive 808 drum kit", "vocal chops", "brazilian phonk elements", "high-energy funk beat"],
    "phoenix": ["heavy sub-bass", "aggressive 808 drum kit", "vocal chops", "brazilian phonk elements", "high-energy funk beat"],
    "funk": ["heavy sub-bass", "aggressive 808 drum kit", "vocal chops", "brazilian phonk elements", "high-energy funk beat"],
    # Phonk / Drift (produtividade, games, academia)
    "phonk": ["aggressive distortion", "cowbell melody", "high-energy phonk", "distorted bass"],
    "drift": ["aggressive distortion", "cowbell melody", "high-energy phonk", "distorted bass"],
    # Cyberpunk / Dark Synth
    "cyberpunk": ["dark atmosphere", "gritty textures", "distorted synthesizers", "dystopian vibe"],
    "dark synth": ["dark atmosphere", "gritty textures", "distorted synthesizers", "dystopian vibe"],
    # Trap / Hip Hop
    "trap": ["sub-bass focus", "crisp hi-hats", "modern trap aesthetics", "punchy kick"],
    "hip hop": ["sub-bass focus", "crisp hi-hats", "modern trap aesthetics", "punchy kick"],
    # EDM / House
    "edm": ["pumping compression", "euphoric leads", "club-ready mix", "uplifting energy"],
    "house": ["pumping compression", "euphoric leads", "club-ready mix", "uplifting energy"],
    # Classical / Orchestral
    "classical": ["concert hall reverb", "grand piano", "soaring strings", "epic cinematic"],
    "orchestral": ["concert hall reverb", "grand piano", "soaring strings", "epic cinematic"],
    # Rock
    "rock": ["punchy drums", "driven guitars", "wide stereo field", "live energy"],
}

# Energia > 80%
_HIGH_ENERGY_TAGS = [
    "sidechained compression",
    "driving bassline",
    "high-energy transients",
    "mastered for clubs",
]

# Nostalgia > 70%
_NOSTALGIA_TAGS = [
    "vintage tube saturation",
    "1980s analog hardware",
    "warm tape hiss",
    "melancholic chord progression",
]

# Presets "The Remix Game" — transformação one-click (upload + cover)
_REMIX_PRESETS: dict[str, list[str]] = {
    "acoustic_soul": [
        "acoustic soul", "nylon guitar", "rhodes piano", "intimate", "no heavy drums",
        "vocal forward", "elegant", "warm room reverb",
    ],
    "cyberpunk_drift": [
        "aggressive synthwave", "distorted 808", "phonk elements", "high energy",
        "dark atmosphere", "gritty textures", "dystopian vibe",
    ],
    "bossa_nova_lounge": [
        "bossa nova rhythm", "nylon guitar solo", "soft percussion", "sophisticated",
        "jazz brasileiro", "brushed snare", "flute", "lounge",
    ],
    "mandelao_808": [
        "brazilian funk", "heavy sub-bass", "aggressive 808", "club master",
        "vocal chops", "high-energy funk beat", "paredão",
    ],
    "lofi_study_mix": [
        "lofi hip hop", "low-pass filter", "vinyl crackle", "rain ambience",
        "study beats", "chill", "nostalgic", "dark lofi",
    ],
}

# Eras conhecidas
_ERA_TAGS: dict[str, list[str]] = {
    "1970s": ["1970s warm analog", "tape saturation", "vintage console"],
    "1980s": ["1980s neon synth", "analog synths", "gated reverb"],
    "1990s": ["90s warm mix", "analog warmth"],
    "2026": ["2026 modern crisp", "modern production", "clean mix"],
}


def _normalize_genre(genre: str) -> str:
    return (genre or "").strip().lower()


def _spatial_tags_for_genre(genre_base: str) -> list[str]:
    """Retorna tags de espacialidade/reverb para o gênero. Fallback de alta qualidade se não houver match."""
    g = _normalize_genre(genre_base)
    if not g:
        return ["wide stereo field", "studio-grade reverb"]
    for key, tags in _SPATIAL_BY_GENRE.items():
        if key in g or g in key:
            return list(tags)
    # Fallback dinâmico: nenhum match → tags genéricas de ALTA QUALIDADE para a API Suno
    return ["crystal clear mix", "balanced frequencies", "wide stereo imaging"]


def _era_tags(era: str | None) -> list[str]:
    if not era or not era.strip():
        return []
    e = era.strip().lower()
    for key, tags in _ERA_TAGS.items():
        if key in e or e in key:
            return list(tags)
    return [f"{era.strip()} sound signature"]


def get_remix_preset_tags(preset_id: str | None) -> list[str]:
    """Retorna tags do preset de remix. Lista vazia se preset inválido."""
    if not preset_id or not preset_id.strip():
        return []
    key = preset_id.strip().lower().replace(" ", "_")
    return list(_REMIX_PRESETS.get(key, []))


def build_suno_prompt(config: StyleConfig) -> str:
    """
    Monta o prompt técnico completo para a API Suno v4.
    Aplica: fidelidade (sempre), espacialidade (por gênero), instrumentação implícita no gênero,
    regras de energia e nostalgia, era, e 'no vocals' se instrumental.
    Se remix_preset estiver definido, prioriza as tags do preset (modo cover/remix).
    """
    parts: list[str] = []

    # 0. Modo Remix: preset define as tags de transformação
    if config.remix_preset and config.remix_preset.strip():
        preset_tags = get_remix_preset_tags(config.remix_preset)
        if preset_tags:
            parts.extend(preset_tags)
            parts.extend(_FIDELITY_TAGS)
            if config.instrumental:
                parts.append("no vocals")
                parts.append("instrumental only")
            seen: set[str] = set()
            unique: list[str] = []
            for p in parts:
                t = p.strip().lower()
                if t and t not in seen:
                    seen.add(t)
                    unique.append(p.strip())
            result = ", ".join(unique)
            while ", ," in result:
                result = result.replace(", ,", ",")
            return result.strip().strip(",").strip()

    # 1. Gênero base (e fusão se houver)
    genre_part = config.genre_base.strip() if config.genre_base else "instrumental"
    if config.genre_fusion and config.genre_fusion.strip():
        genre_part = f"{genre_part} fused with {config.genre_fusion.strip()}"
    parts.append(genre_part)

    # 2. Fidelidade (sempre)
    parts.extend(_FIDELITY_TAGS)

    # 3. Espacialidade por gênero
    parts.extend(_spatial_tags_for_genre(config.genre_base))

    # 4. Energia > 80%
    if config.energy > 80:
        parts.extend(_HIGH_ENERGY_TAGS)

    # 5. Nostalgia > 70%
    if config.nostalgia > 70:
        parts.extend(_NOSTALGIA_TAGS)

    # 6. Era
    parts.extend(_era_tags(config.era))

    # 7. Instrumental
    if config.instrumental:
        parts.append("no vocals")
        parts.append("instrumental only")

    # Junta em uma string única, sem duplicatas e sem vírgulas duplicadas (evita confusão na API Suno)
    seen: set[str] = set()
    unique: list[str] = []
    for p in parts:
        token = p.strip().lower()
        if token and token not in seen:
            seen.add(token)
            unique.append(p.strip())

    result = ", ".join(unique)
    # Limpeza final: remove vírgulas duplicadas ou espaços em excesso que possam confundir a API
    while ", ," in result:
        result = result.replace(", ,", ",")
    return result.strip().strip(",").strip()
