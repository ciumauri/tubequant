"""Admin: cache / scrape de B-roll a partir de sítios sem API (Fase 1, Mixkit)."""
from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_admin_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.asset_scraper import LookupResponse, ScrapeRequest, ScrapeResponse
from app.services.asset_scraper_query import normalize_asset_scraper_query
from app.services.asset_scraper_service import ensure_supported_source, lookup, run_scrape
from app.services.scraper_broll_registry import STOCK_BROLL_ID_MIXKIT
from app.services.stock_video_platform_settings_service import resolve_stock_video_runtime_config

router = APIRouter(
    prefix="/api/admin/asset-scraper",
    tags=["admin-asset-scraper"],
)

logger = logging.getLogger(__name__)


def _require_mixkit_routes_enabled(db: Session) -> None:
    r = resolve_stock_video_runtime_config(db)
    if not r.scraper_broll_enabled or STOCK_BROLL_ID_MIXKIT not in r.scraper_enabled_source_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Scraper Mixkit desligado: no Admin → Vídeo, active «Permitir scraper de B-roll (Mixkit)» no bloco de fontes "
                "e a opção «Mixkit», ou defina FEATURE_SCRAPER_BROLL no .env quando não houver valor no banco."
            ),
        )


@router.get("/lookup", response_model=LookupResponse)
def asset_scraper_lookup(
    source: str = Query(..., description="ex. mixkit"),
    q: str = Query(..., min_length=1, description="Query (será normalizada)"),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Procura no cache; não executa HTTP ao Mixkit."""
    _require_mixkit_routes_enabled(db)
    try:
        ensure_supported_source(source)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    row = lookup(db, source_id=source.strip().lower(), query_raw=q)
    if row is None:
        qn = normalize_asset_scraper_query(q)
        return LookupResponse(
            found=False,
            source_id=source.strip().lower(),
            query_normalized=qn,
        )
    ca = row.created_at.isoformat() if row.created_at else None
    return LookupResponse(
        found=True,
        source_id=row.source_id,
        query_normalized=row.query_normalized,
        public_url=row.public_url,
        source_page_url=row.source_page_url,
        created_at=ca,
    )


@router.post("/scrape", response_model=ScrapeResponse)
def asset_scraper_scrape(
    body: ScrapeRequest,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """
    Garante um URL em cache: devolve entrada existente ou faz scrape HTTP (Mixkit) e grava.
    """
    _require_mixkit_routes_enabled(db)
    try:
        out = run_scrape(db, source_id=body.source, query_raw=body.query)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except httpx.HTTPError as e:
        logger.warning("HTTP Mixkit: %s", e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Falha HTTP ao aceder ao Mixkit: {e!s}",
        ) from e
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(e),
        ) from e
    return ScrapeResponse(
        source_id=out.source_id,
        query_raw=out.query_raw,
        query_normalized=out.query_normalized,
        cached=out.cached,
        public_url=out.public_url,
        source_page_url=out.source_page_url,
        listing_url=out.listing_url,
    )
