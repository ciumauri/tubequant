"""
Ponto de extensão para B-roll a partir de cache de scraper (fontes sem API).
Não integra ainda a prioridade Pexels/Pixabay; use lookup explícito ou o admin.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.asset_scraper_query import normalize_asset_scraper_query
from app.services.asset_scraper_service import SOURCE_MIXKIT, lookup


def get_mixkit_scraped_public_url_if_enabled(
    db: Session,
    query: str,
) -> str | None:
    """
    Se FEATURE_SCRAPER_BROLL estiver activo, devolve URL pública em cache
    (Mixkit) ou None se não existir entrada — não dispara scrape.
    """
    if not settings.feature_scraper_broll:
        return None
    qn = normalize_asset_scraper_query(query)
    if not qn:
        return None
    row = lookup(db, source_id=SOURCE_MIXKIT, query_raw=qn)
    if row is None:
        return None
    return (row.public_url or "").strip() or None
