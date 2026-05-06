"""
Catálogo canónico de idiomas para roteiro / canal / narração (BCP-47).
Fonte única da plataforma; o admin restringe um subconjunto em platform_settings.
"""

from __future__ import annotations

from typing import TypedDict

# Alinhar rótulos com apps/web/lib/channel-languages.ts (valores idênticos).
SCRIPT_LOCALE_CATALOG: list[dict[str, str]] = [
    {"value": "pt-BR", "label": "Português (Brasil)"},
    {"value": "pt-PT", "label": "Português (Portugal)"},
    {"value": "en-US", "label": "English (US)"},
    {"value": "en-GB", "label": "English (UK)"},
    {"value": "es", "label": "Español"},
    {"value": "es-ES", "label": "Español (España)"},
    {"value": "es-MX", "label": "Español (Latam)"},
    {"value": "fr", "label": "Français"},
    {"value": "fr-FR", "label": "Français (France)"},
    {"value": "it", "label": "Italiano"},
    {"value": "it-IT", "label": "Italiano (Italia)"},
    {"value": "de", "label": "Deutsch"},
    {"value": "hi", "label": "Hindi"},
    {"value": "ja", "label": "日本語"},
    {"value": "zh-CN", "label": "中文 (简体)"},
]

VALID_SCRIPT_LOCALE_VALUES: frozenset[str] = frozenset(
    e["value"] for e in SCRIPT_LOCALE_CATALOG
)


def resolve_canonical_locale(value: str | None, *, default: str = "pt-BR") -> str:
    """
    Mapeia entrada do cliente (pt-br, PT-br, fr) para o valor canónico do catálogo.
    Se não reconhecer, devolve default quando value é vazio; senão levanta ValueError.
    """
    if value is None or not str(value).strip():
        return default if default in VALID_SCRIPT_LOCALE_VALUES else next(iter(VALID_SCRIPT_LOCALE_VALUES))
    s = str(value).strip().replace("_", "-")
    sl = s.lower()
    for v in VALID_SCRIPT_LOCALE_VALUES:
        if v.lower() == sl:
            return v
    raise ValueError(f"Idioma não suportado pela plataforma: {value!r}")


def catalog_subset_for_values(values: list[str]) -> list[dict[str, str]]:
    """Preserva a ordem do catálogo; ignora valores desconhecidos."""
    want = {v for v in values if v in VALID_SCRIPT_LOCALE_VALUES}
    return [e for e in SCRIPT_LOCALE_CATALOG if e["value"] in want]
