"""
Registo central de *fontes* B-roll por scraper (sem API estável).

Objetivo de manutenção e eventual white-label: novas fontes ou aposentar uma fonte
devem tocar, em princípio, **aqui** + o módulo de implementação HTTP (ex. ``mixkit_public_scraper``)
+ ``run_scrape`` / adaptadores, **não** regras espalhadas com strings soltas.

Convenção:
- **ID canónico** (ex. ``STOCK_BROLL_ID_MIXKIT``) é a chave em ``platform_settings`` e em
  ``scraper_enabled_sources``. Não confundir com o domínio comercial: se a integração for
  retirada, remove-se a entrada, o *adapter* e, se necessário, limpa-se a lista na BD.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

# --- IDs canónicos (único sítio para o valor da *string* usada em JSON/BD) ---

# Implementação: ``mixkit_public_scraper`` + ``asset_scraper_service.run_scrape`` (Fase 1).
STOCK_BROLL_ID_MIXKIT: str = "mixkit"
"""Chave de plugin para o stock scraper com cache em ``scraped_assets`` (não apagar à toa: migração)."""

# Implementação: ``pikwizard_public_scraper`` + ``asset_scraper_service.run_scrape`` (HTML/JSON exposto).
STOCK_BROLL_ID_PIKWIZARD: str = "pikwizard"

# Alias de compat com código que importava ``SOURCE_MIXKIT`` de ``asset_scraper_service``.
SOURCE_MIXKIT: str = STOCK_BROLL_ID_MIXKIT

# Quais fontes o worker consegue **executar** hoje (subset de ``SCRAPER_BROLL_ENTRIES``).
# Ao adicionar uma fonte nova, incrementar aqui **quando** ``run_scrape`` souber tratar o ``source_id``.
ASSET_SCRAPER_IMPLEMENTED_IDS: frozenset[str] = frozenset(
    {
        STOCK_BROLL_ID_MIXKIT,
        STOCK_BROLL_ID_PIKWIZARD,
    }
)


@dataclass(frozen=True, slots=True)
class ScraperBrollSourceEntry:
    """Uma opção de fonte *scraper* exposta ao painel (admin) e à validação de config."""

    id: str
    label: str
    label_pt: str
    description_pt: str = ""


# Ordem: UI e fallback (quando a BD devolve a mesma ordem) seguem esta lista.
# **Aqui** se regista uma nova fonte para o catálogo; a implementação vive noutro módulo.
SCRAPER_BROLL_ENTRIES: tuple[ScraperBrollSourceEntry, ...] = (
    ScraperBrollSourceEntry(
        id=STOCK_BROLL_ID_MIXKIT,
        label="Mixkit",
        label_pt="Mixkit",
        description_pt="Stock de vídeo sem API (HTTP, cache em scraped_assets).",
    ),
    ScraperBrollSourceEntry(
        id=STOCK_BROLL_ID_PIKWIZARD,
        label="Pikwizard",
        label_pt="Pikwizard",
        description_pt="Stock de vídeo sem API (HTML/JSON exposto, cache em scraped_assets).",
    ),
)

KNOWN_SCRAPER_SOURCE_IDS: frozenset[str] = frozenset(e.id for e in SCRAPER_BROLL_ENTRIES)


def scraper_source_catalog_for_admin() -> list[dict[str, str]]:
    """Lista JSON para GET ``/admin/stock-video-pipeline`` (checkboxes e rótulos)."""
    return [
        {
            "id": e.id,
            "label": e.label,
            "label_pt": e.label_pt,
            "description_pt": e.description_pt,
        }
        for e in SCRAPER_BROLL_ENTRIES
    ]


def ordered_valid_scraper_ids_from_list(raw: list) -> list[str]:
    """Preserva ordem do painel; filtra a ``KNOWN``; sem duplicados."""
    seen: set[str] = set()
    out: list[str] = []
    for item in raw:
        x = str(item).strip().lower()
        if not x or x not in KNOWN_SCRAPER_SOURCE_IDS or x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out


def stock_dict_from_broll_scrape(
    source_id: str, *, public_url: str, query_normalized: str
) -> dict[str, Any]:
    """Formato único usado por ``StockBrollProvider`` após ``run_scrape``."""
    return {
        "source": source_id,
        "url": public_url,
        "query": query_normalized,
        "duration": None,
    }


def run_broll_scrape_sync(
    db: Any,
    source_id: str,
    query_raw: str,
    *,
    listing_pick_offset: int = 0,
    clip_orientation: str | None = None,
) -> Optional[dict[str, Any]]:
    """
    Executa scrape B-roll se ``source_id`` tiver implementação; senão None (sem excepção).
    *db*: sessão SQLAlchemy (tipagem solta para evitar import circular).
    """
    sid = (source_id or "").strip().lower()
    if sid not in ASSET_SCRAPER_IMPLEMENTED_IDS:
        return None
    from app.services.asset_scraper_service import run_scrape

    result = run_scrape(
        db,
        source_id=sid,
        query_raw=query_raw,
        listing_pick_offset=listing_pick_offset,
        clip_orientation=clip_orientation,
    )
    return stock_dict_from_broll_scrape(
        sid,
        public_url=result.public_url,
        query_normalized=result.query_normalized,
    )
