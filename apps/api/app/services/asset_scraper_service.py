"""Orquestra cache + scrape HTTP para fonte mixkit (Fase 1)."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.scraped_asset import ScrapedAsset
from app.repositories.scraped_assets_repository import ScrapedAssetsRepository
from app.services.asset_scraper_query import normalize_asset_scraper_query
from app.services.mixkit_public_scraper import MixkitScrapeResult, scrape_mixkit_first_mp4
from app.services.pikwizard_public_scraper import (
    PikwizardScrapeResult,
    scrape_pikwizard_first_mp4,
)
from app.services.scraper_broll_registry import (
    ASSET_SCRAPER_IMPLEMENTED_IDS,
    SOURCE_MIXKIT,
)

logger = logging.getLogger(__name__)

# Re-export: ID canónico e conjunto de fontes que ``run_scrape`` executa (alinhado ao registo).
_SUPPORTED = ASSET_SCRAPER_IMPLEMENTED_IDS


def _scrape_storage_key(
    query_normalized: str,
    listing_pick_offset: int,
    clip_orientation: str | None,
) -> str:
    """Chave em ``scraped_assets``: offset 0 mantém compat com linhas antigas só com a query."""
    qn = (query_normalized or "").strip()
    base = qn if int(listing_pick_offset) == 0 else f"{qn}|p{int(listing_pick_offset)}"
    o = (clip_orientation or "").strip().lower()
    if o in ("landscape", "portrait"):
        return f"{base}|o:{o[0]}"
    return base


@dataclass
class ScrapeRunResult:
    source_id: str
    query_raw: str
    query_normalized: str
    cached: bool
    public_url: str
    source_page_url: str | None
    listing_url: str | None


def ensure_supported_source(source_id: str) -> None:
    if (source_id or "").strip().lower() not in _SUPPORTED:
        raise ValueError(
            f"source não suportado: {source_id!r} (Fase 1: {', '.join(sorted(_SUPPORTED))})"
        )


def lookup(
    db: Session,
    *,
    source_id: str,
    query_raw: str,
) -> ScrapedAsset | None:
    ensure_supported_source(source_id)
    qn = normalize_asset_scraper_query(query_raw)
    if not qn:
        return None
    return ScrapedAssetsRepository(db).get_by_source_and_query(
        source_id=source_id.strip().lower(), query_normalized=qn
    )


def run_scrape(
    db: Session,
    *,
    source_id: str,
    query_raw: str,
    listing_pick_offset: int = 0,
    clip_orientation: str | None = None,
) -> ScrapeRunResult:
    ensure_supported_source(source_id)
    sid = source_id.strip().lower()
    qn = normalize_asset_scraper_query(query_raw)
    if not qn:
        raise ValueError("query vazia")

    repo = ScrapedAssetsRepository(db)
    storage_key = _scrape_storage_key(qn, listing_pick_offset, clip_orientation)
    row = repo.get_by_source_and_query(sid, storage_key)
    if row is not None:
        return ScrapeRunResult(
            source_id=sid,
            query_raw=query_raw,
            query_normalized=qn,
            cached=True,
            public_url=row.public_url,
            source_page_url=row.source_page_url,
            listing_url=None,
        )

    result: MixkitScrapeResult | PikwizardScrapeResult
    if sid == SOURCE_MIXKIT:
        result = scrape_mixkit_first_mp4(
            qn,
            listing_pick_offset=listing_pick_offset,
            clip_orientation=clip_orientation,
        )
    else:
        result = scrape_pikwizard_first_mp4(
            qn,
            listing_pick_offset=listing_pick_offset,
            clip_orientation=clip_orientation,
        )
    row = repo.upsert(
        source_id=sid,
        query_normalized=storage_key,
        public_url=result.public_url,
        source_page_url=result.item_page_url,
    )
    logger.info(" asset scrape guardado: source=%s q=%s", sid, qn)
    return ScrapeRunResult(
        source_id=sid,
        query_raw=query_raw,
        query_normalized=qn,
        cached=False,
        public_url=row.public_url,
        source_page_url=row.source_page_url,
        listing_url=result.listing_url,
    )

