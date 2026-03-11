"""
Serviço para estimar CPM por keyword: infere nicho pelo texto e consulta CPM no repositório.
Dados de CPM vêm da tabela cpm_configs (populada por seed_cpm_data.py, fonte: LenosTube 2025).
"""
from __future__ import annotations

from app.repositories.cpm_repository import CPMRepository

# Mapeamento keyword -> nicho (substrings PT/EN). Ordem importa: mais específico primeiro.
_NICHE_MAPPING: list[tuple[tuple[str, ...], str]] = [
    (
        ("finance", "finanças", "investing", "investimentos", "stocks", "crypto", "trading", "wealth", "money", "passive income", "side hustle"),
        "financas",
    ),
    (("negócios", "business", "startup", "empreendedorismo"), "negócios"),
    (("tech", "tecnologia", "software", "ai ", " programação", "coding", "developer"), "tecnologia"),
    (("sport", "esportes", "futebol", "soccer", "basketball", "workout", "fitness", "gym"), "esportes"),
    (("game", "jogos", "gaming", "gamer", "playstation", "xbox", "nintendo"), "jogos"),
    (("educação", "education", "learn", "curso", "course", "tutorial", "how to", "aprender"), "educação"),
    (("saúde", "health", "dieta", "diet", "medicina", "medicine"), "saúde"),
    (("beleza", "beauty", "makeup", "skincare"), "beleza"),
    (("moda", "fashion", "style", "outfit"), "moda"),
    (("viagem", "travel", "trip", "vacation", "turismo"), "viagem"),
    (("howto", "how to", "diy", "passo a passo"), "howto"),
    (("entretenimento", "entertainment", "movie", "filme", "série", "series", "netflix"), "entretenimento"),
    (("música", "music", "song", "band", "banda", "singer"), "música"),
    (("lifestyle", "vida", "life", "daily", "rotina"), "lifestyle"),
    (("comédia", "comedy", "humor", "funny", "stand up"), "comédia"),
    (("culinária", "recipe", "receita", "cooking", "food", "comida", "kitchen"), "culinária"),
]

# Fallback só quando a tabela cpm_configs está vazia (seed não rodou). USD.
_FALLBACK_CPM: dict[str, tuple[float, float]] = {
    "US": (2.5, 6.0),
    "BR": (0.8, 2.5),
    "UK": (2.0, 5.0),
    "CA": (2.0, 5.5),
    "AU": (3.0, 7.0),
    "DE": (2.0, 5.5),
    "default": (2.0, 6.0),
}


def infer_niche_from_keyword(keyword: str) -> str:
    """Infere o nicho a partir do texto da keyword (substring em PT/EN)."""
    if not (keyword or keyword.strip()):
        return "default"
    lower = keyword.lower().strip()
    for words, niche in _NICHE_MAPPING:
        if any(w in lower for w in words):
            return niche
    return "default"


def get_estimated_cpm_label(
    keyword: str,
    country_code: str,
    cpm_repo: CPMRepository,
) -> str:
    """
    Retorna o label de CPM estimado em USD (ex: "~$5–$30").
    Usa cpm_configs no banco; fallback in-memory só se não houver dado.
    """
    country_code = (country_code or "US").upper()
    niche = infer_niche_from_keyword(keyword or "")
    config = cpm_repo.get_cpm_config(niche, country_code)
    if config:
        return f"~${int(config.cpm_min)}–${int(config.cpm_max)}"
    if country_code != "US":
        config = cpm_repo.get_cpm_config(niche, "US")
    if config:
        return f"~${int(config.cpm_min)}–${int(config.cpm_max)}"
    cpm_min, cpm_max = _FALLBACK_CPM.get(country_code) or _FALLBACK_CPM["default"]
    return f"~${int(cpm_min)}–${int(cpm_max)}"
