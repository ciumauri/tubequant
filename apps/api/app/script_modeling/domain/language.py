"""
Idioma da modelagem e dos roteiros: tags BCP-47 / ISO, sem travar em PT/EN.
Prompts escolhem templates por família linguística ou modo genérico (FR, IT, HI, …).
"""

from __future__ import annotations

from typing import Literal

MirrorLocale = Literal["pt", "en", "es"]

# Famílias com templates dedicados no Motor C (budget/discipline por idioma).
PromptFamily = Literal["pt-br", "pt-pt", "en", "es", "generic"]

# Nomes em inglês para o modelo (instruções estáveis).
_DISPLAY_EXACT: dict[str, str] = {
    "pt-br": "Brazilian Portuguese",
    "pt-pt": "European Portuguese (Portugal)",
    "en": "English",
    "en-us": "English (United States)",
    "en-gb": "English (United Kingdom)",
    "es": "Spanish",
    "es-es": "Spanish (Spain)",
    "es-mx": "Spanish (Latin America)",
    "fr": "French",
    "fr-fr": "French",
    "it": "Italian",
    "it-it": "Italian",
    "de": "German",
    "de-de": "German",
    "hi": "Hindi",
    "hi-in": "Hindi",
    "ja": "Japanese",
    "ja-jp": "Japanese",
    "zh": "Chinese",
    "zh-cn": "Chinese (Simplified)",
    "zh-tw": "Chinese (Traditional)",
    "ko": "Korean",
    "ko-kr": "Korean",
    "ar": "Arabic",
    "ru": "Russian",
    "tr": "Turkish",
    "nl": "Dutch",
    "pl": "Polish",
    "uk": "Ukrainian",
}


def normalize_script_language_tag(language: str | None) -> str:
    """
    Normaliza para um tag usado na API (BCP-47 simplificado).
    Aceita pt-BR, pt-br, en, fr-FR; default pt-BR.
    """
    if not language or not str(language).strip():
        return "pt-BR"
    s = str(language).strip().replace("_", "-")
    # Preserva caso comum pt-BR / en-US
    parts = s.split("-")
    if len(parts) == 1:
        return parts[0].lower()
    primary = parts[0].lower()
    rest = "-".join(parts[1:])
    return f"{primary}-{rest}" if rest else primary


def script_language_prompt_family(raw: str | None) -> PromptFamily:
    """Classificação para escolher blocos de prompt (pt-br / pt-pt / en / es / generic)."""
    tag = normalize_script_language_tag(raw).lower()
    if tag == "pt-pt" or tag.startswith("pt-pt"):
        return "pt-pt"
    if tag.startswith("pt"):
        return "pt-br"
    if tag.startswith("es"):
        return "es"
    if tag.startswith("en"):
        return "en"
    return "generic"


def script_output_display_en(raw: str | None) -> str:
    """Nome do idioma em inglês para instruções ao LLM (qualquer locale)."""
    tag = normalize_script_language_tag(raw)
    tl = tag.lower()
    if tl in _DISPLAY_EXACT:
        return _DISPLAY_EXACT[tl]
    # Region variants: fr-CA → French
    base = tl.split("-")[0] if "-" in tl else tl
    if base in _DISPLAY_EXACT:
        return _DISPLAY_EXACT[base]
    if base == "pt":
        return "Brazilian Portuguese" if "pt-pt" not in tl else "European Portuguese (Portugal)"
    return f"the language/locale {tag} (write as a native speaker would)"


def build_script_language_instruction(raw: str | None) -> str:
    """
    Instrução monolíngue para geração de roteiro/ideias; cobre qualquer idioma com TTS.
    """
    family = script_language_prompt_family(raw)
    display = script_output_display_en(raw)
    if family == "pt-br":
        return (
            f"IMPORTANTE: Gere TODO o conteúdo em {display}. "
            "Use termos e expressões naturais; sem misturar outros idiomas."
        )
    if family == "pt-pt":
        return (
            f"IMPORTANTE: Gere TODO o conteúdo em {display}. "
            "Vocabulário e registo adequados a Portugal; sem misturar pt-BR, inglês ou espanhol."
        )
    if family == "es":
        return (
            f"IMPORTANTE: Genere TODO el contenido en {display}. "
            "Sin mezclar otros idiomas. Léxico natural para hispanohablantes."
        )
    if family == "en":
        return (
            f"IMPORTANT: Write the ENTIRE output in {display} only. "
            "No Portuguese or Spanish. Natural idioms for the target audience."
        )
    return (
        f"OUTPUT LANGUAGE (mandatory): Write the ENTIRE script in {display} only.\n"
        "- Use native-level vocabulary, grammar, and cultural references for that language/region.\n"
        "- Do not mix other languages. Plain text suitable for TTS (no markdown, no # headings).\n"
        "- Keep examples and metaphors inside the user niche/subniche; do not import unrelated industries."
    )


# ---------------------------------------------------------------------------
# Compat: chamadas antigas usam "código" — repassar tag normalizada inteira.
# ---------------------------------------------------------------------------

def script_locale_to_generation_code(language: str | None) -> str:
    """Alias: retorna tag normalizada (ex.: fr-FR), não mais só pt-br/en/es."""
    return normalize_script_language_tag(language)


def script_generation_label(code: str | None) -> str:
    """Rótulo legível (inglês) para metadados/prompts — use script_output_display_en."""
    return script_output_display_en(code)


def cross_language_modeling_rules(
    output_display_en: str,
    niche: str,
    subniche: str,
) -> str:
    """
    Regras de modelagem quando o vídeo de referência pode estar noutro idioma
    do que o canal/roteiro alvo.
    """
    n = (niche or "").strip() or "the user's niche"
    sn = (subniche or "").strip() or n
    return f"""
CROSS-LANGUAGE MODELING (read carefully):
- The reference video title may be in ANY language. Replicate only the RETENTION SPINE (pacing, curiosity layering, payoff timing)—not a literal translation.
- All spoken lines and examples MUST be in {output_display_en}, tailored to niche "{n}" / "{sn}".
- Do NOT copy topic-specific examples from the reference if they belong to another vertical; invent equivalent examples in {output_display_en} that fit the niche.
""".strip()


def normalize_mirror_locale(language: str | None) -> MirrorLocale:
    """
    Mapeia códigos BCP-47 / abreviações para o conjunto de prompts disponíveis.

    - pt* → português (limpeza PT-BR no assembler)
    - en* → inglês
    - es* → espanhol
    - ausente ou idioma sem template dedicado → **en** (fallback internacional, não PT)
    """
    if not language or not str(language).strip():
        return "en"
    l = str(language).strip().lower().replace("_", "-")
    if l.startswith("pt"):
        return "pt"
    if l.startswith("es"):
        return "es"
    if l.startswith("en"):
        return "en"
    return "en"
