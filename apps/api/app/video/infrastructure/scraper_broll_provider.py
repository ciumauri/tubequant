"""
Ponto de extensão para B-roll a partir de cache de scraper (fontes sem API).
A prioridade global (API vs Mixkit) em tempo de produção vem de ``stock_video_providers`` (admin).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.services.asset_scraper_query import normalize_asset_scraper_query
from app.services.asset_scraper_service import SOURCE_MIXKIT, lookup
from app.services.stock_video_platform_settings_service import resolve_stock_video_runtime_config


def get_mixkit_scraped_public_url_if_enabled(
    db: Session,
    query: str,
) -> str | None:
    """
    Se a config global permitir o scraper (Mixkit), devolve URL pública em cache
    ou None se não existir — não dispara HTTP ao Mixkit.
    """
    r = resolve_stock_video_runtime_config(db)
    if r.broll_mode not in ("scraper", "both"):
        return None
    if not (r.mixkit_enabled and r.scraper_broll_enabled):
        return None
    qn = normalize_asset_scraper_query(query)
    if not qn:
        return None
    row = lookup(db, source_id=SOURCE_MIXKIT, query_raw=qn)
    if row is None:
        return None
    return (row.public_url or "").strip() or None
